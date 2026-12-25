# services/nlp_service.py
# Multilingual NLP pipeline for Tamil + English medical consultation text
# Handles: Tamil Unicode script, Roman transliteration (Tanglish), code-mixed speech,
# STT noise normalization, and symptom extraction with confidence scoring.

import re
import unicodedata
from backend.services.ai_service import SYMPTOM_KEYWORDS, TAMIL_SYMPTOM_MAP


# ─────────────────────────────────────────────────────────────────────────────
# TRANSLITERATION NORMALIZER
# Maps common STT inconsistencies and alternative spellings to a canonical form.
# Web Speech API (ta-IN) can produce different romanizations for the same Tamil
# word, and (en-IN) mangles Tamil words differently. We normalize both.
# ─────────────────────────────────────────────────────────────────────────────

# Phonetic equivalence table: (pattern, replacement) applied in order
_PHONETIC_RULES = [
    # Long vowels
    (r'\baa\b', 'a'), (r'aa', 'a'),
    (r'\bee\b', 'i'), (r'ee(?=[^l])', 'i'),
    (r'\boo\b', 'u'), (r'oo(?=[^n])', 'u'),
    # Consonant clusters
    (r'zh', 'l'),   # ழ  →  l  (retroflex lateral)
    (r'ndh', 'nd'), # ந → n
    (r'tth', 'th'), # த → th
    (r'kk', 'k'),
    (r'pp', 'p'),
    (r'tt', 't'),
    (r'nn', 'n'),
    (r'mm', 'm'),
    (r'rr', 'r'),
    (r'll', 'l'),
    (r'ss', 's'),
    # STT-specific corruptions
    (r'\bkaay', 'kay'),
    (r'\birum', 'irum'),
    (r'\bthala', 'thalai'),
    (r'\bvayir', 'vayir'),
    (r'\bnenji', 'nenju'),
    (r'\bmooch', 'moochu'),
    (r'\bthond', 'thond'),
    (r'\bvanth', 'vanth'),
]

# Tanglish filler words to strip (don't carry symptom meaning)
_TANGLISH_FILLERS = {
    'irukku', 'iruku', 'iruchu', 'irukka', 'irukke',
    'varuthu', 'varatu', 'varudu',
    'achu', 'aachu', 'aayi',
    'romba', 'rombha', 'romba',
    'illai', 'illa', 'illaa',
    'solren', 'solran', 'solvom',
    'patient', 'doctor', 'hospital',
    'panren', 'panrom', 'pannrom',
    'theriyala', 'therila', 'theriyilla',
    'kidaikkala', 'kidaila',
    'pochu', 'agirom', 'aguthu',
    'la', 'le', 'ku', 'kku', 'nu', 'na', 'a',
}

# Tamil script Unicode range: U+0B80–U+0BFF
_TAMIL_SCRIPT_RE = re.compile(r'[\u0B80-\u0BFF]')

# Common Tamil medical abbreviations / shorthand the STT misreads
_MEDICAL_CORRECTIONS = {
    'bp high': 'high blood pressure',
    'bp low': 'low blood pressure',
    'sugar': 'diabetes',
    'pressure': 'high blood pressure',
    'thyroid problem': 'thyroid',
    'heart beat fast': 'palpitations',
    'heart pounding': 'palpitations',
    'urine burning': 'burning urination',
    'urine frequent': 'frequent urination',
    'stomach burning': 'heartburn',
    'eye yellow': 'yellow eyes',
    'skin yellow': 'yellow skin',
    'knee swelling': 'swelling',
    'leg swelling': 'swelling',
}

# Extended Tanglish → English medical phrase map
# These are phrases that commonly appear in STT output for Tamil speakers
_TANGLISH_TO_ENGLISH = {
    # Fever
    'kaaychal': 'fever', 'kaychal': 'fever', 'kaichal': 'fever',
    'juram': 'fever', 'jwaram': 'fever',
    # Cough
    'irumal': 'cough', 'kasam': 'cough', 'kasavu': 'cough',
    # Headache
    'thalaivaali': 'headache', 'thalai vali': 'headache',
    'thalai valikuthu': 'headache', 'thalai suttuthu': 'dizziness',
    'thalai suttu': 'dizziness', 'talai suttuthu': 'dizziness',
    # Stomach
    'vayiru vali': 'stomach pain', 'stomach vali': 'stomach pain',
    'vayitru pokku': 'diarrhea', 'poncha': 'diarrhea', 'vatram': 'diarrhea',
    # Vomiting / nausea
    'vanthi': 'vomiting', 'vomit achu': 'vomiting',
    'kumayttal': 'nausea', 'vanthi varuthu': 'nausea',
    # Body pain
    'udal vali': 'body pain', 'mela vali': 'body pain',
    # Chest
    'nenju vali': 'chest pain', 'nenjil vali': 'chest pain',
    'maarbu vali': 'chest pain',
    # Breathing
    'moochu vanala': 'shortness of breath', 'eliya moochu': 'shortness of breath',
    'breath kidaikkala': 'shortness of breath',
    # Throat
    'thondai vali': 'sore throat', 'thondaippu': 'sore throat',
    # Nose
    'mooku oottu': 'runny nose', 'mooku oottam': 'runny nose',
    # Other symptoms
    'thummal': 'sneezing', 'thummaal': 'sneezing',
    'nadenam': 'chills', 'nada nada': 'chills',
    'viyarvai': 'sweating', 'varthai': 'sweating',
    'pasikala': 'loss of appetite', 'pasi illai': 'loss of appetite',
    'mughu vali': 'back pain', 'muthu vali': 'back pain',
    'muttu vali': 'joint pain', 'maruppu vali': 'joint pain',
    'thoal erithal': 'rash', 'thoal pathai': 'rash',
    'arippu': 'itching', 'thoal arippu': 'itching',
    'veekkam': 'swelling', 'veenga irukku': 'swelling',
    'adikadi siru neer': 'frequent urination', 'adikadi toilet': 'frequent urination',
    'manjal thoal': 'yellow skin', 'manjal niram': 'yellow skin',
    'manjal kann': 'yellow eyes',
    'mala sikkal': 'constipation',
    'thaagam': 'excessive thirst', 'rosham': 'excessive thirst',
    'vasanai theriyala': 'loss of smell', 'smell illai': 'loss of smell',
    'rusi theriyala': 'loss of taste', 'taste illai': 'loss of taste',
    'thookam varala': 'insomnia', 'thookam kidaikkala': 'insomnia',
    'patattam': 'anxiety', 'padpadppu': 'anxiety',
    'kazhutu vali': 'neck pain',
    'vaai punn': 'mouth ulcers', 'vaai vali': 'mouth pain',
    'karuppu niram toilet': 'dark urine', 'siruneer karuppu': 'dark urine',
    'toilet la ratham': 'blood in urine',
    'bathroom la ratham': 'blood in stool',
    'susti': 'fatigue', 'susty': 'fatigue', 'thalarvu': 'fatigue',
    'chakkar': 'dizziness',
    'heart veri veri': 'palpitations',
    'kann teriyala': 'blurred vision',
    'thanni kudikaanum': 'excessive thirst',
}

# Tamil Unicode script → meaning map (for Tamil script STT output)
_TAMIL_SCRIPT_MAP = {
    'காய்ச்சல்': 'fever',
    'இருமல்': 'cough',
    'தலைவலி': 'headache',
    'தளர்வு': 'fatigue',
    'உடல்வலி': 'body pain',
    'குமட்டல்': 'nausea',
    'வாந்தி': 'vomiting',
    'வயிற்றுப்போக்கு': 'diarrhea',
    'நெஞ்சு வலி': 'chest pain',
    'மூச்சு வாங்குகிறது': 'shortness of breath',
    'தொண்டை வலி': 'sore throat',
    'மூக்கு ஒழுகுகிறது': 'runny nose',
    'தும்மல்': 'sneezing',
    'குளிர் நடுங்குதல்': 'chills',
    'வியர்வை': 'sweating',
    'பசிக்கவில்லை': 'loss of appetite',
    'வயிற்று வலி': 'stomach pain',
    'முதுகு வலி': 'back pain',
    'மூட்டு வலி': 'joint pain',
    'தலை சுற்றுகிறது': 'dizziness',
    'தோல் அரிப்பு': 'itching',
    'அரிப்பு': 'itching',
    'வீக்கம்': 'swelling',
    'சிறுநீர் அடிக்கடி': 'frequent urination',
    'மஞ்சள் தோல்': 'yellow skin',
    'மஞ்சள் கண்': 'yellow eyes',
    'மலச்சிக்கல்': 'constipation',
    'இதயம் படபடக்கிறது': 'palpitations',
    'கண் பார்வை மங்கல்': 'blurred vision',
    'தாகம்': 'excessive thirst',
    'வாசனை தெரியவில்லை': 'loss of smell',
    'ருசி தெரியவில்லை': 'loss of taste',
    'தூக்கம் வரவில்லை': 'insomnia',
    'பதட்டம்': 'anxiety',
    'கழுத்து வலி': 'neck pain',
    'வாய் புண்': 'mouth ulcers',
    'சிறுநீர் கருப்பு': 'dark urine',
    'சிறுநீரில் ரத்தம்': 'blood in urine',
    'மலத்தில் ரத்தம்': 'blood in stool',
}


class NLPService:
    """
    Multilingual NLP pipeline for Tamil + English medical consultation text.

    Pipeline stages:
    1. Unicode normalization (NFC)
    2. Tamil script → English translation (phrase-level)
    3. Tanglish → English conversion (phrase-level, longest-match)
    4. Medical abbreviation correction
    5. Phonetic normalization (for STT variants)
    6. Filler word removal
    7. Symptom extraction (English keyword matching on normalized text)
    8. Confidence scoring
    """

    def process(self, raw_text: str) -> dict:
        """
        Full NLP pipeline for a consultation transcript.
        Returns structured result with normalized text, detected language,
        extracted symptoms, and confidence scores.
        """
        if not raw_text or not raw_text.strip():
            return {
                'normalized_text': '',
                'detected_language': 'unknown',
                'has_tamil': False,
                'has_english': False,
                'symptoms': [],
                'symptom_confidences': {},
                'word_count': 0,
            }

        # Stage 1: Unicode normalize
        text = unicodedata.normalize('NFC', raw_text.strip())

        # Stage 2: Detect languages
        has_tamil_script = bool(_TAMIL_SCRIPT_RE.search(text))
        words = text.lower().split()
        has_tanglish = any(w in _TANGLISH_TO_ENGLISH for w in words) or \
                       any(phrase in text.lower() for phrase in _TANGLISH_TO_ENGLISH)
        has_english = bool(re.search(r'[a-zA-Z]', text))

        if has_tamil_script and has_english:
            detected_lang = 'code-mixed'
        elif has_tamil_script:
            detected_lang = 'tamil'
        elif has_tanglish:
            detected_lang = 'tanglish'
        else:
            detected_lang = 'english'

        # Stage 3: Translate Tamil script phrases → English
        normalized = text
        for tamil_phrase, english in sorted(_TAMIL_SCRIPT_MAP.items(), key=lambda x: -len(x[0])):
            if tamil_phrase in normalized:
                normalized = normalized.replace(tamil_phrase, ' ' + english + ' ')

        # Stage 4: Longest-match Tanglish → English conversion
        normalized_lower = normalized.lower()
        # Sort by phrase length (longest first) to avoid partial matches
        for phrase, english in sorted(_TANGLISH_TO_ENGLISH.items(), key=lambda x: -len(x[0])):
            if phrase in normalized_lower:
                normalized_lower = normalized_lower.replace(phrase, ' ' + english + ' ')
        normalized = normalized_lower

        # Stage 5: Medical shorthand corrections
        for shorthand, full in _MEDICAL_CORRECTIONS.items():
            normalized = normalized.replace(shorthand, ' ' + full + ' ')

        # Stage 6: Phonetic normalization (STT spelling variants)
        for pattern, replacement in _PHONETIC_RULES:
            normalized = re.sub(pattern, replacement, normalized)

        # Stage 7: Clean up multiple spaces, strip fillers at word boundaries
        words_norm = normalized.split()
        words_norm = [w for w in words_norm if w not in _TANGLISH_FILLERS]
        normalized = ' '.join(words_norm)
        normalized = re.sub(r'\s+', ' ', normalized).strip()

        # Stage 8: Symptom extraction with confidence scoring
        symptoms, confidences = self._extract_symptoms_scored(raw_text, normalized)

        return {
            'original_text': raw_text,
            'normalized_text': normalized,
            'detected_language': detected_lang,
            'has_tamil': has_tamil_script or has_tanglish,
            'has_english': has_english,
            'symptoms': symptoms,
            'symptom_confidences': confidences,
            'word_count': len(raw_text.split()),
        }

    def _extract_symptoms_scored(self, original: str, normalized: str) -> tuple:
        """
        Multi-pass symptom extraction with confidence scoring.
        Pass 1: English keywords on normalized text (high confidence)
        Pass 2: Tamil/Tanglish keywords on original text (medium confidence)
        Pass 3: Fuzzy phonetic matching on normalized text (lower confidence)
        """
        found = {}  # symptom -> confidence (0-1)

        orig_lower = original.lower()
        norm_lower = normalized.lower()

        # Pass 1: English keyword matching on normalized text
        for symptom, keywords in SYMPTOM_KEYWORDS.items():
            for kw in keywords:
                if kw in norm_lower:
                    found[symptom] = max(found.get(symptom, 0), 0.95)
                    break
                # Also check original text for English words
                if kw in orig_lower:
                    found[symptom] = max(found.get(symptom, 0), 0.90)
                    break

        # Pass 2: Tamil/Tanglish direct keyword matching on original
        orig_nfc = unicodedata.normalize('NFC', original)
        for symptom, keywords in TAMIL_SYMPTOM_MAP.items():
            for kw in keywords:
                kw_lower = kw.lower()
                if kw_lower in orig_lower or kw in orig_nfc:
                    found[symptom] = max(found.get(symptom, 0), 0.90)
                    break

        # Pass 3: Check if Tanglish-translated normalized text reveals more symptoms
        for symptom, keywords in SYMPTOM_KEYWORDS.items():
            if symptom in found:
                continue
            for kw in keywords:
                if kw in norm_lower:
                    found[symptom] = max(found.get(symptom, 0), 0.75)
                    break

        # Sort by confidence descending
        sorted_symptoms = sorted(found.keys(), key=lambda s: found[s], reverse=True)
        confidences = {s: round(found[s] * 100, 1) for s in sorted_symptoms}

        return sorted_symptoms, confidences

    def normalize_for_storage(self, raw_text: str) -> str:
        """
        Return a clean, human-readable version of the transcript for storage
        in the patient's medical record. Preserves meaning while cleaning noise.
        """
        result = self.process(raw_text)
        # Keep original if it's already clean English, otherwise use normalized
        if result['detected_language'] == 'english':
            return raw_text.strip()
        # For Tamil/mixed: provide both original and normalized
        norm = result['normalized_text']
        if norm and norm != raw_text.strip():
            return f"{raw_text.strip()}\n\n[Normalized: {norm}]"
        return raw_text.strip()

    def get_language_summary(self, raw_text: str) -> str:
        """Human-readable language detection summary."""
        result = self.process(raw_text)
        lang_labels = {
            'english': 'English',
            'tamil': 'Tamil (Unicode)',
            'tanglish': 'Tamil (Romanized/Tanglish)',
            'code-mixed': 'Tamil-English mixed',
            'unknown': 'Unknown',
        }
        return lang_labels.get(result['detected_language'], result['detected_language'])


# Singleton instance
nlp_service = NLPService()
