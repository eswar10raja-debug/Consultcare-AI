# services/ai_service.py
# AI Pipeline: Symptom extraction → Disease prediction → Prescription generation

import pickle
from pathlib import Path
import numpy as np

# ─────────────────────────────────────────────
# SYMPTOM LIST (84 common symptoms)
# ─────────────────────────────────────────────
ALL_SYMPTOMS = [
    "fever", "cough", "headache", "fatigue", "body_pain", "nausea", "vomiting",
    "diarrhea", "chest_pain", "shortness_of_breath", "sore_throat", "runny_nose",
    "sneezing", "chills", "sweating", "loss_of_appetite", "weight_loss",
    "abdominal_pain", "back_pain", "joint_pain", "muscle_ache", "dizziness",
    "rash", "itching", "swelling", "bleeding", "bruising", "frequent_urination",
    "burning_urination", "dark_urine", "yellow_skin", "yellow_eyes", "constipation",
    "bloating", "gas", "heartburn", "acid_reflux", "palpitations", "irregular_heartbeat",
    "high_blood_pressure", "low_blood_pressure", "numbness", "tingling", "weakness",
    "confusion", "memory_loss", "depression", "anxiety", "insomnia", "excessive_thirst",
    "blurred_vision", "eye_pain", "ear_pain", "hearing_loss", "toothache",
    "neck_stiffness", "shoulder_pain", "knee_pain", "ankle_pain", "foot_pain",
    "hair_loss", "dry_skin", "oily_skin", "acne", "cold_hands_feet", "pale_skin",
    "red_eyes", "watery_eyes", "mouth_ulcers", "difficulty_swallowing",
    "hoarse_voice", "loss_of_smell", "loss_of_taste", "facial_pain",
    "night_sweats", "unexplained_bruising", "blood_in_urine", "blood_in_stool",
    "mucus_in_stool", "rectal_bleeding", "painful_periods", "irregular_periods"
]

# ─────────────────────────────────────────────
# SAMPLE DATASET - Disease to Symptoms mapping
# ─────────────────────────────────────────────
# Disease model is trained offline from the common-OP dataset and saved as a model bundle.

# ─────────────────────────────────────────────
# KEYWORD SYNONYMS for symptom extraction
# ─────────────────────────────────────────────

# ── TAMIL SYMPTOM KEYWORDS (transliterated + Tamil script) ───────────────────
# Covers spoken Tamil words that appear in Web Speech API output (ta-IN locale)
# and mixed Tamil-English (Tanglish) that doctors and patients commonly use.
TAMIL_SYMPTOM_MAP = {
    "fever":               ["kaaychal", "kaychal", "jwaram", "kaichal", "juram", "காய்ச்சல்"],
    "cough":               ["irumal", "kasam", "kasavu", "இருமல்"],
    "headache":            ["thalaivaali", "thalai vali", "thalai valikuthu", "தலைவலி"],
    "fatigue":             ["thalarvu", "udal thalarvu", "susti", "susty", "தளர்வு"],
    "body_pain":           ["udal vali", "uba vali", "mela vali", "உடல்வலி"],
    "nausea":              ["vanthi varuthu", "kumayttal", "vomit feeling", "குமட்டல்"],
    "vomiting":            ["vanthi", "vomit achu", "வாந்தி"],
    "diarrhea":            ["poncha", "vatram", "loose motion", "வயிற்றுப்போக்கு", "vayitru pokku"],
    "chest_pain":          ["nenju vali", "nenjil vali", "maarbu vali", "நெஞ்சு வலி"],
    "shortness_of_breath": ["moochu vanala", "eliya moochu", "breath kidaikkala", "மூச்சு வாங்குகிறது"],
    "sore_throat":         ["thondai vali", "thondaippu", "தொண்டை வலி"],
    "runny_nose":          ["mooku oottu", "mooku oottam", "மூக்கு ஒழுகுகிறது"],
    "sneezing":            ["thummal", "thummaal", "தும்மல்"],
    "chills":              ["nadenam", "nada nada", "குளிர் நடுங்குதல்"],
    "sweating":            ["viyarvai", "varthai", "வியர்வை"],
    "loss_of_appetite":    ["pasikala", "pasi illai", "sapida pidikkala", "பசிக்கவில்லை"],
    "abdominal_pain":      ["vayiru vali", "stomach vali", "வயிற்று வலி"],
    "back_pain":           ["mughu vali", "muthu vali", "முதுகு வலி"],
    "joint_pain":          ["muttu vali", "maruppu vali", "மூட்டு வலி"],
    "dizziness":           ["thalai suttu", "talai suttuthu", "chakkar", "தலை சுற்றுகிறது"],
    "rash":                ["thoal erithal", "thoal pathai", "தோல் அரிப்பு"],
    "itching":             ["arippu", "thoal arippu", "அரிப்பு"],
    "swelling":            ["veekkam", "veenga irukku", "வீக்கம்"],
    "frequent_urination":  ["adikadi siru neer", "adikadi toilet", "சிறுநீர் அடிக்கடி"],
    "yellow_skin":         ["manjal thoal", "manjal niram", "மஞ்சள் தோல்"],
    "yellow_eyes":         ["manjal kann", "மஞ்சள் கண்"],
    "constipation":        ["mala sikkal", "bathroom pokamatenguthu", "மலச்சிக்கல்"],
    "palpitations":        ["heart veri veri", "இதயம் படபடக்கிறது"],
    "blurred_vision":      ["kann teriyala", "kann parppu kurainjiruchu", "கண் பார்வை மங்கல்"],
    "excessive_thirst":    ["thaagam", "rosham", "thanni kudikaanum", "தாகம்"],
    "loss_of_smell":       ["vasanai theriyala", "smell illai", "வாசனை தெரியவில்லை"],
    "loss_of_taste":       ["rusi theriyala", "taste illai", "ருசி தெரியவில்லை"],
    "insomnia":            ["thookam varala", "thookam kidaikkala", "தூக்கம் வரவில்லை"],
    "anxiety":             ["patattam", "padpadppu", "nervous agirom", "பதட்டம்"],
    "neck_stiffness":      ["kazhutu vali", "kali pidichuchu", "கழுத்து வலி"],
    "mouth_ulcers":        ["vaai punn", "vaai vali", "வாய் புண்"],
    "dark_urine":          ["karuppu niram toilet", "siruneer karuppu", "சிறுநீர் கருப்பு"],
    "blood_in_urine":      ["toilet la ratham", "siruneer blood", "சிறுநீரில் ரத்தம்"],
    "blood_in_stool":      ["bathroom la ratham", "mala blood", "மலத்தில் ரத்தம்"],
}

SYMPTOM_KEYWORDS = {
    "fever": ["fever", "high temperature", "temperature", "pyrexia", "febrile", "hot"],
    "cough": ["cough", "coughing", "dry cough", "wet cough", "persistent cough"],
    "headache": ["headache", "head pain", "head ache", "throbbing head", "migraine"],
    "fatigue": ["fatigue", "tired", "tiredness", "exhausted", "weakness", "lethargy", "weak"],
    "body_pain": ["body pain", "body ache", "muscle pain", "myalgia", "all over pain"],
    "nausea": ["nausea", "nauseous", "feeling sick", "want to vomit", "queasy"],
    "vomiting": ["vomiting", "vomit", "threw up", "throwing up", "puking"],
    "diarrhea": ["diarrhea", "loose stool", "loose motion", "watery stool", "stomach upset"],
    "chest_pain": ["chest pain", "chest tightness", "chest discomfort", "pain in chest"],
    "shortness_of_breath": ["shortness of breath", "difficulty breathing", "breathlessness", "can't breathe"],
    "sore_throat": ["sore throat", "throat pain", "throat ache", "scratchy throat", "throat infection"],
    "runny_nose": ["runny nose", "nasal discharge", "nose running", "rhinorrhea"],
    "sneezing": ["sneezing", "sneezes", "frequent sneezing"],
    "chills": ["chills", "shivering", "cold chills", "rigors"],
    "sweating": ["sweating", "excessive sweat", "night sweats", "perspiration"],
    "loss_of_appetite": ["loss of appetite", "no appetite", "not eating", "don't feel like eating"],
    "weight_loss": ["weight loss", "losing weight", "lost weight"],
    "abdominal_pain": ["abdominal pain", "stomach pain", "belly pain", "tummy pain", "abdomen pain"],
    "back_pain": ["back pain", "lower back pain", "upper back pain", "spine pain"],
    "joint_pain": ["joint pain", "joint ache", "pain in joints", "arthralgia"],
    "muscle_ache": ["muscle ache", "muscle pain", "muscle cramp", "myalgia"],
    "dizziness": ["dizziness", "dizzy", "lightheaded", "spinning", "vertigo"],
    "rash": ["rash", "skin rash", "rashes", "skin eruption", "hives"],
    "itching": ["itching", "itch", "itchy skin", "pruritus"],
    "swelling": ["swelling", "swollen", "edema", "inflammation"],
    "frequent_urination": ["frequent urination", "urinating frequently", "urinate often", "polyuria"],
    "burning_urination": ["burning urination", "burning while urinating", "painful urination", "dysuria"],
    "dark_urine": ["dark urine", "brown urine", "cola colored urine"],
    "yellow_skin": ["yellow skin", "skin yellowing", "jaundice"],
    "yellow_eyes": ["yellow eyes", "yellowing of eyes", "jaundice eyes"],
    "constipation": ["constipation", "constipated", "no bowel movement", "hard stool"],
    "bloating": ["bloating", "bloated", "distended abdomen", "gas buildup"],
    "heartburn": ["heartburn", "burning sensation in chest", "acid burning"],
    "acid_reflux": ["acid reflux", "reflux", "stomach acid coming up"],
    "palpitations": ["palpitations", "heart racing", "fast heartbeat", "irregular heartbeat"],
    "high_blood_pressure": ["high blood pressure", "hypertension", "bp high"],
    "low_blood_pressure": ["low blood pressure", "hypotension", "bp low"],
    "numbness": ["numbness", "numb", "no sensation"],
    "tingling": ["tingling", "pins and needles", "prickling sensation"],
    "confusion": ["confusion", "confused", "disoriented"],
    "depression": ["depression", "depressed", "feeling low", "hopeless", "sadness"],
    "anxiety": ["anxiety", "anxious", "panic", "worry", "nervousness"],
    "insomnia": ["insomnia", "can't sleep", "sleeplessness", "difficulty sleeping"],
    "excessive_thirst": ["excessive thirst", "very thirsty", "polydipsia", "always thirsty"],
    "blurred_vision": ["blurred vision", "blurry vision", "vision problems", "can't see clearly"],
    "loss_of_smell": ["loss of smell", "can't smell", "anosmia"],
    "loss_of_taste": ["loss of taste", "can't taste", "ageusia"],
    "facial_pain": ["facial pain", "face pain", "cheek pain", "sinus pain"],
    "night_sweats": ["night sweats", "sweating at night", "wake up sweating"],
    "blood_in_urine": ["blood in urine", "hematuria", "urine with blood"],
    "blood_in_stool": ["blood in stool", "rectal bleeding", "bloody stool"],
    "pale_skin": ["pale skin", "pallor", "looking pale"],
    "cold_hands_feet": ["cold hands", "cold feet", "cold extremities"],
    "hair_loss": ["hair loss", "losing hair", "baldness", "alopecia"],
    "dry_skin": ["dry skin", "skin dryness", "flaky skin"],
    "mouth_ulcers": ["mouth ulcers", "canker sores", "ulcers in mouth"],
    "hoarse_voice": ["hoarse voice", "hoarseness", "voice change", "raspy voice"],
    "neck_stiffness": ["neck stiffness", "stiff neck", "neck pain"],
    "shoulder_pain": ["shoulder pain", "pain in shoulder"],
    "knee_pain": ["knee pain", "pain in knee"],
    "wheezing": ["wheezing", "whistling sound while breathing"],
    "itchy_eyes": ["itchy eyes", "itching eyes", "itchiness of eye"],
    "skin_redness": ["skin redness", "red skin", "skin irritation"],
    "stiffness": ["joint stiffness", "stiffness", "stiff joints"],
}


class AIService:
    """Stage 1 common-OP symptom model. Historical symptoms are intentionally excluded."""

    def __init__(self):
        model_path = Path(__file__).resolve().parents[1] / 'models' / 'consultcare_stage1_common_op.pkl'
        if not model_path.exists():
            raise FileNotFoundError(
                f'Stage 1 model not found: {model_path}. Run train_common_op.py first.'
            )
        with model_path.open('rb') as f:
            bundle = pickle.load(f)
        self.rf_model = bundle['model']
        self.feature_columns = bundle['features']
        self.classes = bundle['classes']
        self.symptom_to_features = bundle['symptom_to_features']
        self.real_source_counts = bundle.get('real_source_counts', {})
        self.synthetic_training = bool(bundle.get('synthetic_training', True))
        self.training_rows = int(bundle.get('training_rows', 0))
        self.last_unmapped_symptoms = []
        # Compatibility for existing tests / callers that inspect this list.
        self.symptom_columns = self.feature_columns

    def extract_symptoms(self, text):
        """Extract English, Tamil and Tanglish symptom tokens from consultation text."""
        import unicodedata
        original = unicodedata.normalize('NFC', text or '')
        lower = original.lower()
        found_symptoms = []
        for symptom, keywords in SYMPTOM_KEYWORDS.items():
            if any(kw in lower for kw in keywords) and symptom not in found_symptoms:
                found_symptoms.append(symptom)
        for symptom, keywords in TAMIL_SYMPTOM_MAP.items():
            if symptom in found_symptoms:
                continue
            if any(kw.lower() in lower or kw in original for kw in keywords):
                found_symptoms.append(symptom)
        return found_symptoms

    def symptoms_to_vector(self, symptoms):
        """Map NLP symptom tokens to the exact 328 source-dataset feature columns."""
        feature_index = {name: i for i, name in enumerate(self.feature_columns)}
        vector = np.zeros(len(self.feature_columns), dtype=np.uint8)
        unmapped = []
        for symptom in dict.fromkeys(symptoms or []):
            mapped = self.symptom_to_features.get(symptom, [])
            valid = [name for name in mapped if name in feature_index]
            if not valid:
                unmapped.append(symptom)
                continue
            for name in valid:
                vector[feature_index[name]] = 1
        self.last_unmapped_symptoms = unmapped
        return vector.reshape(1, -1)

    def predict_disease(self, symptoms, past_symptoms=None):
        """Return top 3 model suggestions from current consultation symptoms only."""
        vec = self.symptoms_to_vector(symptoms)
        if not np.any(vec):
            return []
        probs = self.rf_model.predict_proba(vec)[0]
        order = np.argsort(probs)[::-1][:3]
        # These are uncalibrated model scores, not clinical probabilities.
        return [(str(self.classes[i]), round(float(probs[i]) * 100, 2)) for i in order]

    def get_review_notes(self, predictions):
        notes = []
        predicted = {d for d, _ in predictions}
        if 'Diabetes (Type 2)' in predicted:
            notes.append('Diabetes requires confirmation with blood glucose and/or HbA1c testing.')
        if 'Hypertension' in predicted:
            notes.append('Hypertension may have no symptoms; confirm with properly measured blood pressure.')
        if 'Obesity' in predicted:
            notes.append('Obesity assessment requires BMI/clinical measurements, not symptoms alone.')
        if 'Dengue' in predicted:
            notes.append('Dengue requires clinical assessment and appropriate laboratory testing.')
        if 'Malaria' in predicted:
            notes.append('Malaria requires laboratory confirmation; fever symptoms alone are insufficient.')
        if 'Tuberculosis (TB)' in predicted:
            notes.append('TB requires clinical assessment and confirmatory investigations.')
        return notes

    def generate_prescription_draft(self, disease, symptoms, patient_name, doctor_name):
        """Generate a prescription draft based on disease."""
        prescriptions_db = {
            "Common Cold": {
                "medicines": [
                    {"name": "Paracetamol 500mg", "dosage": "1 tablet", "duration": "3 days", "instructions": "After meals"},
                    {"name": "Cetirizine 10mg", "dosage": "1 tablet at night", "duration": "3 days", "instructions": "Before sleep"},
                    {"name": "Cough Syrup (Benadryl)", "dosage": "2 tsp", "duration": "5 days", "instructions": "3 times daily"}
                ],
                "instructions": "Rest well, drink warm fluids, avoid cold drinks."
            },
            "Influenza": {
                "medicines": [
                    {"name": "Oseltamivir (Tamiflu) 75mg", "dosage": "1 capsule", "duration": "5 days", "instructions": "Twice daily with food"},
                    {"name": "Paracetamol 650mg", "dosage": "1 tablet", "duration": "5 days", "instructions": "Every 6 hrs if fever"},
                    {"name": "ORS Sachets", "dosage": "1 sachet in water", "duration": "As needed", "instructions": "For hydration"}
                ],
                "instructions": "Complete bed rest. Isolate from others. Drink plenty of fluids."
            },
            "COVID-19": {
                "medicines": [
                    {"name": "Paracetamol 650mg", "dosage": "1 tablet", "duration": "5 days", "instructions": "Every 6 hrs if fever"},
                    {"name": "Zinc 50mg", "dosage": "1 tablet daily", "duration": "10 days", "instructions": "After meals"},
                    {"name": "Vitamin C 1000mg", "dosage": "1 tablet daily", "duration": "14 days", "instructions": "Morning"},
                    {"name": "Vitamin D3 60000 IU", "dosage": "1 sachet weekly", "duration": "4 weeks", "instructions": "With milk"}
                ],
                "instructions": "Home isolation mandatory. Monitor oxygen levels. Seek emergency care if SpO2 < 94%."
            },
            "Malaria": {
                "medicines": [
                    {"name": "Artemether+Lumefantrine (Coartem)", "dosage": "4 tablets", "duration": "3 days", "instructions": "Twice daily with food"},
                    {"name": "Paracetamol 500mg", "dosage": "1 tablet", "duration": "3 days", "instructions": "Every 6 hrs if fever"}
                ],
                "instructions": "Complete the full course. Do not stop even if feeling better."
            },
            "Dengue": {
                "medicines": [
                    {"name": "Paracetamol 500mg", "dosage": "1 tablet", "duration": "5 days", "instructions": "Every 6 hrs for fever"},
                    {"name": "ORS Sachets", "dosage": "2 sachets daily", "duration": "7 days", "instructions": "Keep hydrated"},
                    {"name": "Papaya leaf extract", "dosage": "30ml", "duration": "5 days", "instructions": "Twice daily"}
                ],
                "instructions": "Avoid aspirin/ibuprofen. Monitor platelet count daily. Rest completely."
            },
            "Typhoid": {
                "medicines": [
                    {"name": "Azithromycin 500mg", "dosage": "1 tablet", "duration": "7 days", "instructions": "Once daily"},
                    {"name": "Paracetamol 500mg", "dosage": "1 tablet", "duration": "5 days", "instructions": "Every 6 hrs if fever"},
                    {"name": "ORS Sachets", "dosage": "2 sachets daily", "duration": "7 days", "instructions": "Stay hydrated"}
                ],
                "instructions": "Eat light, easily digestible food. Complete antibiotic course."
            },
            "Diabetes": {
                "medicines": [
                    {"name": "Metformin 500mg", "dosage": "1 tablet", "duration": "30 days (ongoing)", "instructions": "Twice daily with meals"},
                    {"name": "Glimepiride 1mg", "dosage": "1 tablet", "duration": "30 days (ongoing)", "instructions": "Before breakfast"}
                ],
                "instructions": "Monitor blood sugar daily. Follow diabetic diet. Regular exercise advised."
            },
            "Hypertension": {
                "medicines": [
                    {"name": "Amlodipine 5mg", "dosage": "1 tablet daily", "duration": "30 days (ongoing)", "instructions": "Morning"},
                    {"name": "Losartan 50mg", "dosage": "1 tablet daily", "duration": "30 days (ongoing)", "instructions": "Morning"}
                ],
                "instructions": "Low sodium diet. Reduce stress. Monitor BP regularly."
            },
            "Asthma": {
                "medicines": [
                    {"name": "Salbutamol Inhaler", "dosage": "2 puffs as needed", "duration": "Ongoing", "instructions": "Use during breathlessness"},
                    {"name": "Budesonide Inhaler", "dosage": "2 puffs twice daily", "duration": "30 days", "instructions": "Morning and night"},
                    {"name": "Montelukast 10mg", "dosage": "1 tablet", "duration": "30 days", "instructions": "Night before sleep"}
                ],
                "instructions": "Avoid triggers (dust, smoke, allergens). Keep inhaler accessible always."
            },
            "UTI": {
                "medicines": [
                    {"name": "Nitrofurantoin 100mg", "dosage": "1 capsule", "duration": "7 days", "instructions": "Twice daily with food"},
                    {"name": "Cranberry Extract 500mg", "dosage": "1 capsule", "duration": "7 days", "instructions": "Daily"}
                ],
                "instructions": "Drink plenty of water (3+ liters/day). Avoid holding urine."
            },
            "Migraine": {
                "medicines": [
                    {"name": "Sumatriptan 50mg", "dosage": "1 tablet at onset", "duration": "As needed", "instructions": "Can repeat after 2 hrs"},
                    {"name": "Naproxen 500mg", "dosage": "1 tablet", "duration": "As needed", "instructions": "With food"},
                    {"name": "Flunarizine 5mg", "dosage": "1 tablet at night", "duration": "30 days", "instructions": "Prevention"}
                ],
                "instructions": "Rest in dark quiet room. Identify and avoid triggers."
            },
            "Hepatitis": {
                "medicines": [
                    {"name": "Silymarin (Milk Thistle) 140mg", "dosage": "1 tablet", "duration": "30 days", "instructions": "Thrice daily"},
                    {"name": "Vitamin B Complex", "dosage": "1 tablet daily", "duration": "30 days", "instructions": "After breakfast"},
                    {"name": "Ursodeoxycholic acid 300mg", "dosage": "1 tablet", "duration": "30 days", "instructions": "Twice daily"}
                ],
                "instructions": "Avoid alcohol completely. Light, easily digestible food. Follow up with LFT."
            }
        }

        # Default prescription if disease not in DB
        default = {
            "medicines": [
                {"name": "Paracetamol 500mg", "dosage": "1 tablet", "duration": "3 days", "instructions": "Every 6 hrs if needed"},
                {"name": "Multivitamin", "dosage": "1 tablet daily", "duration": "7 days", "instructions": "After breakfast"}
            ],
            "instructions": "Rest well. Drink plenty of fluids. Follow up if symptoms persist."
        }

        data = prescriptions_db.get(disease, default)

        return {
            "patient_name": patient_name,
            "doctor_name": doctor_name,
            "disease": disease,
            "symptoms": symptoms,
            "medicines": data["medicines"],
            "general_instructions": data["instructions"]
        }


# Singleton instance
ai_service = AIService()
