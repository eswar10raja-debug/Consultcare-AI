# ConsultCare

An AI-assisted healthcare web application. Patients register, find doctors, book appointments and
download prescriptions. Doctors manage appointments, record consultations (typing or speech),
get AI decision-support suggestions, and issue prescriptions.

> **Medical disclaimer:** The AI disease predictions and prescription drafts are decision-support
> tools only. They are **not** a medical diagnosis and must always be reviewed by a qualified doctor.
> The prediction model is trained on a small, hand-written symptom table (synthetic data), so it
> has not been clinically validated.

---

## 1. Project overview

| Role | What they can do |
|------|------------------|
| Patient | Register with OTP, log in, search doctors, book/cancel appointments, view records and prescriptions, download prescription PDFs, rate doctors after a completed visit, read notifications |
| Doctor | Log in, accept / reject / reschedule / complete appointments, set weekly availability, open the file of patients who booked with them, record consultations by typing or speech (Tamil, English, mixed), get AI symptom extraction and disease suggestions, edit and save prescriptions, see issued prescriptions, read notifications |

## 2. Technologies used

- **Backend:** Python, Flask, Flask-SQLAlchemy, Flask-Migrate (Alembic), Flask-WTF (CSRF), Flask-Limiter, Flask-SocketIO
- **Database:** MySQL 8 (driver: PyMySQL)
- **ML / NLP:** scikit-learn Random Forest common-OP Stage 1 model, custom Tamil / Tanglish / English symptom extraction
- **PDF:** ReportLab
- **Frontend:** HTML, CSS, JavaScript (no framework). Speech input uses the browser's Web Speech API.

## 3. Project folder structure

```
consultcare/
├── app.py                  # starts the application
├── run.py                  # beginner helper: checks setup, updates tables, starts the app
├── config.py               # settings read from .env
├── requirements.txt        # packages needed to run
├── requirements-dev.txt    # + pytest (for tests)
├── .env.example            # template for your private .env file
├── sql/create_database.sql # run once in MySQL Workbench
├── migrations/             # database table definitions (Alembic)
├── backend/
│   ├── __init__.py         # creates the app (security, errors, pages)
│   ├── extensions.py       # db, csrf, limiter, socketio
│   ├── cli.py              # command: flask --app app seed-demo
│   ├── sockets.py          # real-time chat rules
│   ├── models/models.py    # the 8 MySQL tables
│   ├── routes/             # auth, patients, doctors, appointments
│   ├── services/           # ai_service, nlp_service, pdf_service, otp_service, db_service
│   └── utils/              # validation.py, auth.py
├── frontend/
│   ├── templates/          # HTML pages
│   └── static/             # CSS + JavaScript
└── tests/                  # automated tests (run on real MySQL)
```

## 4. Required software

1. **Python 3.10, 3.11 or 3.12** (the pinned scikit-learn / numpy versions do not install on Python 3.13+)
2. **MySQL Server 8.0+** (MySQL Workbench is only a viewer/editor. The *server* must be installed and running too.)
3. **MySQL Workbench** (optional, but handy)
4. A modern browser. Use **Chrome or Edge** if you want speech input.

## 5. MySQL database setup

1. Open **MySQL Workbench** and connect to your local server (usually `localhost`, port 3306).
2. Open `sql/create_database.sql` (File → Open SQL Script).
3. **Change** `ChangeThisPassword123` to your own password, then click the lightning-bolt button to run it.
   This creates the empty database `consultcare` and a user `consultcare_user`.
4. Remember the password. You will put it in `.env` in the next step.

*(For the automated tests you also need a second, empty database. See section 12.)*

## 6. Environment variable configuration

1. Copy `.env.example` to a new file named `.env`
   - Windows PowerShell: `copy .env.example .env`
   - macOS / Linux: `cp .env.example .env`
2. Open `.env` and fill in:
   - `SECRET_KEY` – generate one with: `python -c "import secrets; print(secrets.token_hex(32))"`
   - `DB_USER` = `consultcare_user`, `DB_PASSWORD` = the password from step 5, `DB_NAME` = `consultcare`
   - `SEED_DEFAULT_PASSWORD` – a password (8+ characters, letters and numbers) for the demo patient
   - `SEED_DOCTOR_PASSWORD` – a password (8+ characters, letters and numbers) for the demo doctor (`DOC01`)
3. **Never share `.env` or upload it to GitHub.** It is already listed in `.gitignore`.

## 7. Dependency installation

```bash
python -m venv venv
# Windows PowerShell:   venv\Scripts\Activate.ps1
# Windows cmd:          venv\Scripts\activate.bat
# macOS / Linux:        source venv/bin/activate
pip install -r requirements.txt
```

## 8. Database initialization

```bash
flask --app app db upgrade        # creates all 8 tables in MySQL
flask --app app seed-demo         # (optional) 1 demo doctor + 1 demo patient
```

`python run.py` (next section) runs the first command for you automatically.
`seed-demo` is safe to run more than once. It refuses to run if `APP_ENV=production`.

## 9. Application execution commands

```bash
python run.py        # recommended: checks everything, then starts the app
# or
python app.py        # starts directly (tables must already exist)
```

Open **http://localhost:5000** in your browser. Health check: http://localhost:5000/api/health

**Demo logins** (after `seed-demo`):

| Role | ID |
|------|----|
| Doctor | `DOC01` (password is `SEED_DOCTOR_PASSWORD`) |
| Patient | `PAT-TEST-0001` |

## 10. Default workflow and available features

1. **Patient registers** → enters details → receives an OTP → account created with a Patient ID and DOB-based initial password.
2. **Patient logs in** with Patient ID + password → searches doctors → books a free slot.
3. **Doctor logs in** → accepts the appointment → clicks *Start* → records the consultation (type or speak) → **Analyze with AI** → reviews predictions → edits the prescription draft → **Save**.
4. The appointment becomes *completed*; the patient sees the record and prescription, downloads the PDF, and can rate the doctor.

**Who can see what**
- A patient can see only their own data.
- A doctor can open a patient's file only if that patient has an appointment with that doctor.
- Doctors cannot read other doctors' appointments.

**Honest list of limits (not implemented / need your action)**
- **SMS/OTP:** no SMS provider is connected. In development the OTP is printed in the server window. In production (`APP_ENV=production`) registration is refused until you add a provider (e.g. Twilio, MSG91) in `backend/services/otp_service.py`.
- **Whisper / text summarization / external AI APIs:** these are **not** part of the project, so no API keys are needed. Speech uses the browser's built-in recognition.
- **Chat:** the server side of the real-time chat is secured and tested, but the dashboards do not yet send messages through it, and messages are not stored.
- **Forgot / reset password:** does not exist in the project. A patient who forgets a password needs an administrator to reset it (not built).
- **ML model:** retrained at every start from a built-in symptom table (about 2–5 seconds). There are no saved model files.
- **Production:** use HTTPS, set `APP_ENV=production`, and run behind a production server. `python app.py` is for development.

## 11. Troubleshooting

| Message | What to do |
|---------|------------|
| `Missing required setting 'SECRET_KEY'` (or `DB_...`) | You have not created / filled `.env`. See section 6. |
| `Access denied for user ...` | `DB_USER` / `DB_PASSWORD` in `.env` do not match the MySQL user from step 5. |
| `Unknown database 'consultcare'` | Run `sql/create_database.sql` in Workbench first. |
| `Can't connect to MySQL server` | MySQL server is not running. Start the MySQL service (Windows: *Services* → *MySQL80* → Start). |
| `RuntimeError: 'cryptography' package is required` | Run `pip install -r requirements.txt` again. |
| `Security token missing or expired` | Reload the page (Ctrl+F5). Do not call the API from another website or tool without the `X-CSRFToken` header. |
| `Too many requests` | Login / OTP are rate-limited. Wait one minute. |
| Microphone button says unavailable | Use Chrome or Edge on `http://localhost` or HTTPS and allow the microphone. |
| `Address already in use` | Another program uses port 5000. Set `FLASK_PORT=5001` in `.env`. |
| `pip install` fails on numpy / scikit-learn | Use Python 3.10–3.12 (see section 4). |
| No OTP arrives | In development look at the **server window**. The code is printed there. |

## 12. Running the automated tests

Tests run against a **real MySQL database** and wipe its tables, so they only run if the database name ends with `_test`.

```sql
-- in MySQL Workbench
CREATE DATABASE consultcare_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
GRANT ALL ON consultcare_test.* TO 'consultcare_user'@'localhost';
```
```bash
pip install -r requirements-dev.txt
# Windows PowerShell:   $env:DB_NAME="consultcare_test"; pytest
# macOS / Linux:        DB_NAME=consultcare_test pytest
```


## Stage 1 common-OP disease suggestion model

- The current Stage 1 model covers 20 common outpatient disease classes and uses only symptoms from the current consultation. Historical symptoms are not passed into Stage 1; they are reserved for a future Stage 2 module.
- The model bundle is `backend/models/consultcare_stage1_common_op.pkl`.
- The training set combines selected rows from `stage1_preprocessed.csv` with rule-generated synthetic augmentation. Synthetic rows are for prototype development only and are not real patient records or clinical evidence.
- Displayed percentages are uncalibrated Random Forest model scores, not medical probabilities or diagnostic confidence.
- Diabetes, hypertension and obesity require objective clinical measurements; dengue, malaria and TB require appropriate clinical/laboratory confirmation. AI suggestions must be reviewed by a licensed clinician.
- To rebuild the model, run `python scripts/train_stage1_common_op.py` from the project root.
