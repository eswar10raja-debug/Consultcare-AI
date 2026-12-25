# ConsultCare Stage 2 integration (experimental)
- Stage 1 Random Forest remains available. The doctor AI analysis endpoint uses Stage 2 CatBoost when an authorized patient has prior records with recognized history tokens; otherwise it falls back to Stage 1.
- Up to three latest medical records supply disease, symptoms and medicine names; total record count is a separate feature. No new database migration is required.
- Stage 2 uses a native CatBoost model and JSON vocabulary/labels converted from the supplied artifacts. Stage 2 feature construction and scores were checked against the supplied vectorizers/model on one example. This is not a full end-to-end test.
- Synthetic training data; scores are uncalibrated and not clinical probabilities. Do not use for clinical decisions without independent validation and clinician review.
- This archive omits the original .env, virtual environment and caches. Copy your existing .env into the project root (next to app.py); do not share secrets. Keep your existing MySQL database and configuration.
- Install requirements in a fresh Python 3.11 virtual environment: pip install -r requirements.txt
- Start using the existing project instructions (see README.md). No live MySQL or browser end-to-end test was performed here.
