// ConsultCare - Main JavaScript Utilities

const API = {
  base: '',

  async request(method, url, data = null) {
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    const opts = {
      method,
      headers: {
        'Content-Type': 'application/json',
        'X-CSRFToken': csrfMeta ? csrfMeta.content : ''
      },
      credentials: 'same-origin'
    };
    if (data) opts.body = JSON.stringify(data);
    try {
      const res = await fetch(this.base + url, opts);
      const text = await res.text();
      let payload;
      try {
        payload = text ? JSON.parse(text) : {};
      } catch (e) {
        payload = {};
      }
      if (!res.ok) {
        return {
          success: false,
          message: payload.message || `Request failed (${res.status}). Please try again.`
        };
      }
      return payload;
    } catch (e) {
      return { success: false, message: 'Network error. Please check your connection and try again.' };
    }
  },

  get: (url) => API.request('GET', url),
  post: (url, data) => API.request('POST', url, data),
  put: (url, data) => API.request('PUT', url, data),
  delete: (url) => API.request('DELETE', url),
};

// Escape text before putting it inside HTML (prevents script injection / XSS).
function esc(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

// ── TOAST NOTIFICATIONS ──────────────────────────────
function showToast(message, type = 'info', duration = 4000) {
  let container = document.getElementById('toast-container');
  if (!container) {
    container = document.createElement('div');
    container.id = 'toast-container';
    container.style.cssText = `
      position: fixed; top: 20px; right: 20px; z-index: 9999;
      display: flex; flex-direction: column; gap: 8px;
    `;
    document.body.appendChild(container);
  }

  const colors = {
    success: '#10b981', error: '#ef4444',
    info: '#0891b2', warning: '#f59e0b'
  };
  const icons = { success: '✓', error: '✕', info: 'ℹ', warning: '⚠' };

  const toast = document.createElement('div');
  toast.style.cssText = `
    background: white; border-radius: 10px; padding: 14px 18px;
    box-shadow: 0 8px 32px rgba(0,0,0,0.15);
    border-left: 4px solid ${colors[type]};
    display: flex; align-items: center; gap: 10px;
    font-family: 'DM Sans', sans-serif; font-size: 0.9rem;
    max-width: 320px; animation: slideIn 0.3s ease;
    color: #1e293b;
  `;
  toast.innerHTML = `
    <span style="color:${colors[type]};font-weight:700">${icons[type]}</span>
    <span>${esc(message)}</span>
  `;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.animation = 'fadeOut 0.3s ease forwards';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// Add keyframe animations
const style = document.createElement('style');
style.textContent = `
  @keyframes slideIn { from { transform: translateX(40px); opacity: 0; } to { transform: translateX(0); opacity: 1; } }
  @keyframes fadeOut { from { opacity: 1; } to { opacity: 0; transform: translateX(20px); } }
`;
document.head.appendChild(style);

// ── LOADING STATE ─────────────────────────────────────
function setLoading(btn, loading, text = '') {
  if (loading) {
    btn._originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = `<span class="spinner" style="width:18px;height:18px;border-width:2px"></span> ${text || 'Loading...'}`;
  } else {
    btn.disabled = false;
    btn.innerHTML = btn._originalText || text;
  }
}

// ── SESSION MANAGEMENT ────────────────────────────────
async function checkSession() {
  const res = await API.get('/api/auth/session');
  return res.success ? res : null;
}

async function logout() {
  await API.post('/api/auth/logout');
  window.location.href = '/';
}

// ── MODAL HELPERS ─────────────────────────────────────
function openModal(id) {
  document.getElementById(id).classList.add('active');
}
function closeModal(id) {
  document.getElementById(id).classList.remove('active');
}
// Close modal on overlay click
document.addEventListener('click', (e) => {
  if (e.target.classList.contains('modal-overlay')) {
    e.target.classList.remove('active');
  }
});

// ── FORMAT DATE ───────────────────────────────────────
function formatDate(dateStr) {
  if (!dateStr) return 'N/A';
  try {
    return new Date(dateStr).toLocaleDateString('en-IN', {
      day: '2-digit', month: 'short', year: 'numeric'
    });
  } catch { return dateStr; }
}

function formatDateTime(dateStr) {
  if (!dateStr) return 'N/A';
  try {
    return new Date(dateStr).toLocaleString('en-IN', {
      day: '2-digit', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit'
    });
  } catch { return dateStr; }
}

// ── STATUS BADGE ──────────────────────────────────────
function statusBadge(status) {
  const map = {
    pending: 'badge-orange', confirmed: 'badge-teal',
    completed: 'badge-green', rejected: 'badge-red',
    cancelled: 'badge-gray', rescheduled: 'badge-purple',
    active: 'badge-green'
  };
  return `<span class="badge ${map[status] || 'badge-gray'}">${esc(status)}</span>`;
}

// ── STAR RATING ───────────────────────────────────────
function renderStarRating(containerId, onRate) {
  const container = document.getElementById(containerId);
  if (!container) return;
  let selected = 0;
  container.innerHTML = '';
  for (let i = 1; i <= 5; i++) {
    const star = document.createElement('span');
    star.className = 'star';
    star.textContent = '★';
    star.dataset.value = i;
    star.addEventListener('mouseover', () => {
      container.querySelectorAll('.star').forEach((s, idx) => {
        s.classList.toggle('filled', idx < i);
      });
    });
    star.addEventListener('mouseout', () => {
      container.querySelectorAll('.star').forEach((s, idx) => {
        s.classList.toggle('filled', idx < selected);
      });
    });
    star.addEventListener('click', () => {
      selected = i;
      if (onRate) onRate(i);
    });
    container.appendChild(star);
  }
}

// ── SYMPTOM TAGS MANAGER ──────────────────────────────
class SymptomTagManager {
  constructor(containerId, hiddenInputId) {
    this.container = document.getElementById(containerId);
    this.hiddenInput = document.getElementById(hiddenInputId);
    this.symptoms = [];
  }
  add(symptom) {
    symptom = symptom.trim().toLowerCase().replace(/\s+/g, '_');
    if (!symptom || this.symptoms.includes(symptom)) return;
    this.symptoms.push(symptom);
    this._render();
  }
  remove(symptom) {
    this.symptoms = this.symptoms.filter(s => s !== symptom);
    this._render();
  }
  _render() {
    this.container.innerHTML = this.symptoms.map(s => `
      <span class="symptom-tag">
        ${esc(s.replace(/_/g, ' '))}
        <span class="remove" data-symptom="${esc(s)}" onclick="symptomMgr.remove(this.dataset.symptom)">×</span>
      </span>
    `).join('');
    if (this.hiddenInput) {
      this.hiddenInput.value = JSON.stringify(this.symptoms);
    }
  }
  getSymptoms() { return this.symptoms; }
  clear() { this.symptoms = []; this._render(); }
}

// ── SPEECH TO TEXT (Simulated) ────────────────────────
const DEMO_CONVERSATIONS = [
  ` Enna problem? Eppo irundhu symptoms irukku?
 Rendu naala cold irukku. Morning-la irundhu continuous-ah thummal varuthu. Mookula thanni maari varuthu, konjam cough-um irukku.
Fever irukka?
 Illa doctor, fever illa. Aana throat konjam irritating-ah irukku.
 Body pain or breathing difficulty irukka?
 Illa doctor, breathing normal-ah irukku. Aana tired-ah feel aaguthu.`,
  ` Sollunga, enna problem?
 Doctor, moonu naala high fever irukku. Tablet eduthalum fever thirumba varuthu.
 Headache irukka?
 Aama doctor, romba severe-ah headache irukku. Kannukku pinnadiyum vali irukku.
 Body pain or joint pain irukka?
 Aama doctor, kai kaal joint ellam romba valikkuthu. Romba weakness-ah irukku.
 Vomiting or skin-la rashes irukka?
 Konjam nausea irukku doctor, aana vomiting illa.`,
  ` Enna problem irukku?
 Doctor, morning-la irundhu vayiru vali irukku. Saapitta konjam nerathula stomach heavy-ah feel aaguthu.
 Vayiru erichal irukka?
 Aama doctor, stomach-la burning sensation irukku. Sometimes bloating-um aaguthu.
 Vomiting or nausea irukka?
 Nausea irukku doctor, but vomiting illa. Sapida interest-um illa.
 Eppo pain adhigama irukku?
Empty stomach-la irukkumbothu pain adhigama irukku.`,
  ` Enna problem?
Doctor, last one week-ah breathing konjam difficult-ah irukku. Especially night time-la adhigama irukku.
 Cough irukka?
 Aama doctor, night-la continuous-ah cough varuthu.
 Moochu vidumbothu whistle maari sound varudha?
 Aama doctor, breathing pannumbothu chest-la whistle sound varuthu.
DChest tightness irukka?
 Aama doctor, chest tight-ah irukku. Walking pannalum seekiram tired aagiduren.`,
  ` Enna problem?
 Doctor, rendu naala urine pogumbothu burning sensation irukku.
 Frequent-ah urine poganuma?
 Aama doctor, konjam konjam-ah urine varuthu. Aana frequent-ah bathroom poganum pola irukku.
 Lower stomach pain irukka?
 Aama doctor, lower abdomen-la konjam pain irukku.
 Fever or back pain irukka?
Fever illa doctor, but weakness-ah irukku.`,
  ` What brings you here today?
 Doctor, for the past few weeks, I have been feeling very thirsty. I drink water frequently.
 Are you urinating more often than usual?
 Yes, doctor. Especially during the night, I wake up several times to urinate.
 Do you feel tired during the day?
 Yes, I feel very weak and tired even after getting enough sleep.
 Have you noticed any changes in your weight?
 Yes, doctor. I have lost some weight recently without trying.`,
  ` Can you explain your problem?
Doctor, I have been getting severe headaches for the last three days. Usually, the pain is on one side of my head.
 Do you experience nausea?
 Yes, doctor. Sometimes I feel like vomiting.
 Does light or loud noise make the headache worse?
 Yes, bright lights make it worse. I prefer staying in a dark room.
 Do you experience dizziness?
 Sometimes, doctor. I also feel very uncomfortable during the headache.`,
  `What symptoms are you experiencing?
 Doctor, I have been sneezing continuously since yesterday morning.
 Do you have a runny nose?
 Yes, doctor. My nose keeps running, and I also experience itching inside my nose.
Are your eyes affected?
 Yes, both eyes are watery and itchy.
 Do you have fever or body pain?
 No, doctor. I don't have fever or body pain.`,
  ` What is your main complaint?
 Doctor, I feel very weak and tired almost every day, even after resting.
 Do you experience dizziness?
 Yes, especially when I stand up suddenly.
 Do you experience shortness of breath?
 Sometimes, especially when climbing stairs or walking for a long time.
Do you have noticed any changes in your appetite?
 Yes, doctor. My appetite has reduced, and I don't feel like eating properly.`,
  ` What problem are you facing?
 Doctor, I frequently experience a burning sensation in my chest, especially after eating.
 Do you experience acid coming back into your throat?
 Yes, doctor. Sometimes I feel a sour taste in my mouth.
Does it happen more often when you lie down?
 Yes, especially after dinner when I go to bed.
 Do you have difficulty swallowing?
No, doctor. But sometimes I feel irritation in my throat.`,
];

function simulateSpeechToText() {
  return DEMO_CONVERSATIONS[Math.floor(Math.random() * DEMO_CONVERSATIONS.length)];
}

// ── MULTILINGUAL SPEECH RECOGNITION (Tamil + English) ───────────────────────
//
// Architecture: Dual-instance parallel recognition
//   Primary   → en-IN  (handles English, Tanglish, and most code-mixed speech)
//   Secondary → ta-IN  (captures pure Tamil script and improves Tamil phonemes)
//
// The primary instance runs continuously and writes to the transcript textarea.
// The secondary instance runs in parallel, accumulating its own final segments.
// When the doctor stops recording, both transcripts are merged — the longer one
// (by character count) wins per sentence boundary, avoiding duplication.
//
// This fixes the previous "cycling" approach which lost words on each restart.
// The backend NLP service then normalises whichever transcript arrives.
// ─────────────────────────────────────────────────────────────────────────────

let _srPrimary   = null;   // en-IN instance
let _srSecondary = null;   // ta-IN instance  (only in 'both' mode)
let _srActive    = false;  // true while recording
let _srTargetId  = null;
let _srCallback  = null;
let _srLang      = 'both';

// Transcript accumulators
let _primaryFinal   = '';
let _secondaryFinal = '';

/**
 * Start multilingual speech recognition.
 * @param {string} targetId   textarea element id
 * @param {Function|null} cb  callback(text) on every update
 * @param {string} lang       'both' | 'english' | 'tamil'
 * @returns {boolean}         true if SR is supported
 */
function startSpeechRecognition(targetId, cb, lang = 'both') {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return false;

  _srTargetId = targetId;
  _srCallback = cb;
  _srLang     = lang;
  _srActive   = true;

  // Seed from any existing content in the textarea
  const existing = (document.getElementById(targetId) || {}).value || '';
  _primaryFinal   = existing;
  _secondaryFinal = existing;

  // Primary: en-IN for English + Tanglish
  _srPrimary = _createInstance('en-IN', 'primary');
  _srPrimary.start();

  // Secondary: ta-IN only when mode is 'both' or 'tamil'
  if (lang !== 'english') {
    _srSecondary = _createInstance('ta-IN', 'secondary');
    _srSecondary.start();
  }

  _updateLangLabel(lang === 'tamil' ? 'ta-IN' : 'en-IN');
  return true;
}

function _createInstance(langCode, role) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const sr = new SR();
  sr.continuous      = true;
  sr.interimResults  = true;
  sr.lang            = langCode;
  sr.maxAlternatives = 3;   // get alternatives for better Tamil coverage

  let sessionFinal = (role === 'primary') ? _primaryFinal : _secondaryFinal;

  sr.onresult = (event) => {
    if (!_srActive) return;
    let interim = '';
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const r = event.results[i];
      // Pick the best alternative — prefer longer (more complete) transcript
      let best = r[0].transcript;
      for (let a = 1; a < r.length; a++) {
        if (r[a].transcript.length > best.length) best = r[a].transcript;
      }
      if (r.isFinal) {
        sessionFinal += best + ' ';
        if (role === 'primary')   _primaryFinal   = sessionFinal;
        if (role === 'secondary') _secondaryFinal = sessionFinal;
      } else {
        interim += best;
      }
    }

    if (role === 'primary') {
      // Primary drives the live textarea display
      const display = sessionFinal + interim;
      const el = document.getElementById(_srTargetId);
      if (el) el.value = display;
      if (_srCallback) _srCallback(display);
      _updateWordCount(display);
    }
    // Secondary runs silently — its final transcript is merged on stop
  };

  sr.onerror = (e) => {
    if (!_srActive) return;
    // Silently restart on recoverable errors
    const recoverable = ['no-speech', 'network', 'aborted', 'audio-capture'];
    if (recoverable.includes(e.error)) {
      setTimeout(() => {
        if (!_srActive) return;
        try {
          sr.abort();
          const fresh = _createInstance(langCode, role);
          if (role === 'primary')   _srPrimary   = fresh;
          if (role === 'secondary') _srSecondary = fresh;
          fresh.start();
        } catch(_) {}
      }, 300);
    }
  };

  sr.onend = () => {
    if (!_srActive) return;
    // Auto-restart to keep continuous recording
    setTimeout(() => {
      if (!_srActive) return;
      try { sr.start(); } catch(_) {}
    }, 100);
  };

  return sr;
}

function _updateLangLabel(activeCode) {
  const label = document.getElementById('rec-lang-label');
  if (!label) return;
  if (_srLang === 'both') {
    label.textContent   = '🔀 Tamil + English';
    label.style.background = '#d1fae5';
    label.style.color   = '#065f46';
  } else if (activeCode === 'ta-IN') {
    label.textContent   = '🇮🇳 Tamil';
    label.style.background = '#fef3c7';
    label.style.color   = '#92400e';
  } else {
    label.textContent   = '🇬🇧 English';
    label.style.background = '#e3f2fd';
    label.style.color   = '#1565c0';
  }
}

function _updateWordCount(text) {
  const el = document.getElementById('transcript-word-count');
  if (!el) return;
  const n = (text || '').trim().split(/\s+/).filter(Boolean).length;
  el.textContent = n + ' word' + (n !== 1 ? 's' : '') + ' recorded';
}

/**
 * Stop all recognition instances.
 * Merges primary + secondary transcripts: for each sentence boundary
 * we keep the longer (more complete) version.
 * @returns {string} merged final transcript
 */
function stopSpeechRecognition() {
  _srActive = false;

  if (_srPrimary)   { try { _srPrimary.abort();   } catch(_) {} _srPrimary   = null; }
  if (_srSecondary) { try { _srSecondary.abort(); } catch(_) {} _srSecondary = null; }

  // Merge: use secondary segments that are meaningfully longer (>10% more chars)
  // than the corresponding primary segment. This captures Tamil words the en-IN
  // engine missed while keeping English accuracy from the en-IN engine.
  const merged = _mergeTranscripts(_primaryFinal.trim(), _secondaryFinal.trim());

  const el = document.getElementById(_srTargetId);
  if (el && merged && merged.length > (el.value || '').length) {
    el.value = merged;
    _updateWordCount(merged);
    if (_srCallback) _srCallback(merged);
  }

  return (el && el.value) || merged || _primaryFinal.trim();
}

function _mergeTranscripts(primary, secondary) {
  if (!secondary || secondary === primary) return primary;
  if (!primary) return secondary;
  // Split both on sentence boundaries
  const splitSentences = t => t.match(/[^.!?\n]+[.!?\n]*/g) || [t];
  const pSentences = splitSentences(primary);
  const sSentences = splitSentences(secondary);
  const maxLen = Math.max(pSentences.length, sSentences.length);
  const result = [];
  for (let i = 0; i < maxLen; i++) {
    const p = (pSentences[i] || '').trim();
    const s = (sSentences[i] || '').trim();
    // Keep secondary sentence if it's meaningfully longer (has more Tamil content)
    result.push(s.length > p.length * 1.1 ? s : p);
  }
  return result.filter(Boolean).join(' ');
}

/** Switch recognition language on-the-fly (while recording) */
function switchRecognitionLanguage(lang) {
  if (!_srActive) { _srLang = lang; return; }
  stopSpeechRecognition();
  setTimeout(() => startSpeechRecognition(_srTargetId, _srCallback, lang), 200);
}

// Enhanced simulate with the 10 supplied consultations.
function simulateSpeechToText(lang = 'both') {
  let samples = DEMO_CONVERSATIONS;
  if (lang === 'tamil') samples = DEMO_CONVERSATIONS.slice(0, 5);
  if (lang === 'english') samples = DEMO_CONVERSATIONS.slice(5);
  return samples[Math.floor(Math.random() * samples.length)];
}

// ── NOTIFICATIONS LOADER ──────────────────────────────
async function loadNotifications() {
  const res = await API.get('/api/patients/notifications');
  if (res.success && res.notifications.length > 0) {
    const badge = document.getElementById('notification-badge');
    const unread = res.notifications.filter(n => !n.read).length;
    if (badge) { badge.textContent = unread; badge.style.display = unread > 0 ? 'flex' : 'none'; }
  }
}
