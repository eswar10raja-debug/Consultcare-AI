# ConsultCare – list of changes

## New files
- `config.py`, `backend/extensions.py`, `backend/models/models.py` (8 MySQL tables), `backend/cli.py` (seed command)
- `backend/sockets.py`, `backend/services/otp_service.py`, `backend/utils/validation.py`, `backend/utils/auth.py`
- `migrations/` (Alembic: creates all tables), `sql/create_database.sql`
- `.env.example`, `.gitignore`, `requirements-dev.txt`
- `tests/` (44 automated tests, run on real MySQL)

## Modified files
- `app.py`, `run.py`, `requirements.txt`, `README.md`, `API_DOCS.md`
- `backend/__init__.py` (app factory, CSRF, safe errors, security headers, page protection)
- `backend/routes/auth.py`, `patients.py`, `doctors.py`, `appointments.py` (rewritten for MySQL + validation + access control)
- `backend/services/db_service.py` (ID generation), `ai_service.py` (reproducible training data, unused imports), `nlp_service.py`, `pdf_service.py` (unused imports only)
- `frontend/static/js/main.js` (syntax error fixed, CSRF header, esc() helper), `frontend/static/css/main.css` (shared styles)
- `frontend/templates/` login, register, index, patient_dashboard, doctor_dashboard (passwords, escaping, ratings, doctor prescriptions + notifications)

## Deleted files
- `mock_db.py` (in-memory fake database), `backend/models/schemas.py` (MongoDB schemas), `.env` (old MongoDB settings and secret)


## Stage 1 common-OP model update

- Replaced startup-generated 29-class RF/DNN demo with a pre-trained 20-class common-OP Random Forest bundle.
- Uses 328 features from the existing preprocessed dataset and an explicit NLP-token-to-dataset-feature map.
- Stage 1 now predicts from current consultation symptoms only; previous medical-record symptoms are not fed into the model.
- Added synthetic augmentation for sparse classes. The model is experimental and has no clinical validation; scores are not calibrated medical probabilities.
- Added doctor-review notes for conditions that require measurements or laboratory confirmation.



DOC01

DOCPASS01