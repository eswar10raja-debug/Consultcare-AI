# ConsultCare-AI

ConsultCare-AI is a Flask/MySQL healthcare consultation web application for patients and doctors. It includes appointment and consultation workflows, AI-assisted symptom/disease suggestions, prescription/PDF generation, real-time chat, and LiveKit-based online consultations.

> **Medical disclaimer:** ConsultCare-AI is a prototype for educational and decision-support use. AI predictions and prescription drafts are not diagnoses or medical advice and must be reviewed by a qualified clinician. The models have not been clinically validated.

## Problem statement

Routine outpatient coordination can require disconnected tools for appointments, consultation records, patient communication, and clinical documentation. ConsultCare-AI provides a single role-based application for common outpatient workflows and optional AI assistance.

## Key features actually implemented

- Patient registration/login, doctor login, appointments, availability, notifications, records, prescriptions, PDF download, and doctor ratings
- Doctor appointment management and patient files
- Manual, browser speech-recognition, and chat-based consultation input
- Stage 1 Random Forest symptom/disease suggestions and Stage 2 CatBoost predictions when the Stage 2 model is available
- LiveKit video/audio rooms and LiveKit data-channel chat
- Socket.IO real-time consultation chat/room authorization
- CSRF protection, session security, rate limiting, validation, and role-based routes

## Technology stack

- **Backend:** Python, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-WTF, Flask-Limiter, Flask-SocketIO
- **Database:** MySQL 8 / PyMySQL
- **AI/ML:** scikit-learn, CatBoost, NumPy/pandas
- **Real-time media:** LiveKit SDK/API
- **Documents:** ReportLab
- **Frontend:** HTML, CSS, JavaScript, browser Web Speech API

## System architecture

```text
Browser
  ├── Flask routes/templates/static assets
  ├── REST APIs ──> Flask services ──> MySQL
  │                   ├── NLP / Stage 1 and Stage 2 prediction services
  │                   └── PDF / OTP / database services
  ├── Socket.IO ──> authorized consultation chat
  └── LiveKit client ──> Flask LiveKit token endpoint ──> LiveKit room
```

## Project structure

```text
consultcare/
├── app.py                     # application entry point
├── run.py                     # setup/helper launcher
├── config.py                  # environment-based configuration
├── backend/
│   ├── routes/                # auth, patients, doctors, appointments, consultations
│   ├── services/              # AI/NLP, database, OTP, PDF and Stage 2 services
│   ├── models/                # SQLAlchemy and local ML model assets
│   ├── utils/                 # authorization and validation
│   └── sockets.py             # Socket.IO handlers
├── frontend/
│   ├── templates/
│   └── static/
├── migrations/
├── scripts/
├── sql/
└── tests/
```

The application directory is `consultcare/`; run commands from that directory unless noted otherwise.

## Installation

1. Install Python 3.10–3.12 and MySQL 8.
2. Create and activate a virtual environment.
3. Install dependencies:

   ```bash
   cd consultcare
   python -m pip install -r requirements.txt
   ```

4. Create the database/user using `sql/create_database.sql` after replacing its placeholder password, or use your own MySQL setup.
5. Copy `.env.example` to `.env` and fill in local values.
6. Initialize the schema:

   ```bash
   flask --app app db upgrade
   ```

## Environment variables

Required/used settings include `SECRET_KEY`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, LiveKit settings (`LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`), and optional demo/OTP/rate-limit settings. See `consultcare/.env.example`. Never commit `.env`.

Generate a Flask secret with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## Run

```bash
cd consultcare
python run.py
# or:
python app.py
```

Open `http://localhost:5000` unless configured otherwise.

## AI/ML disease prediction workflow

Symptom text or selected symptom fields are normalized/extracted and sent to the prediction services. Stage 1 is a Random Forest common outpatient model; Stage 2 uses the bundled CatBoost model/preprocessing assets when applicable and available. Prediction scores are model outputs, not calibrated clinical probabilities. Suggested conditions require clinician review.

The repository `.gitignore` excludes datasets and trained model binaries. If these assets are not present locally, restore or train them separately using the project scripts/assets documented in the repository.

## LiveKit video, audio, and chat

The backend issues LiveKit participant tokens for authorized appointments. LiveKit credentials remain server-side; the browser receives the server URL and short-lived room token. The dashboards use LiveKit for room audio/video and data-channel chat. Browser support and microphone permissions are required.

Socket.IO consultation chat is also implemented for authorized participants, subject to the dashboard and server configuration in this project.

## Repository and security

- `.env` and `.env.*` are ignored except for `.env.example`.
- Virtual environments, caches, datasets, model binaries, uploads, patient records, databases/backups, logs, and temporary files should not be committed.
- `.env.example` contains placeholders only.
- Before publishing, audit `git status`, staged files, credential patterns, and file sizes.

## Medical disclaimer

ConsultCare-AI does not replace professional diagnosis, clinical examination, laboratory testing, or treatment. It must not be relied upon for emergency or definitive medical decisions.
