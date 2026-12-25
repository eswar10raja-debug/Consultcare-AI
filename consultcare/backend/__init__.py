# backend/__init__.py
# Application factory: builds and configures the Flask app.

import logging
import os

from flask import Flask, jsonify, redirect, render_template, request, session
from flask_limiter.errors import RateLimitExceeded
from flask_wtf.csrf import CSRFError
from sqlalchemy import text
from werkzeug.exceptions import HTTPException

from backend.extensions import csrf, db, limiter, migrate, socketio
from backend.utils.validation import ApiError
from config import CONFIGS

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def create_app(config_name='default'):
    app = Flask(
        __name__,
        static_folder=os.path.join(ROOT_DIR, 'frontend', 'static'),
        template_folder=os.path.join(ROOT_DIR, 'frontend', 'templates'),
    )
    app.config.from_object(CONFIGS[config_name]())

    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')

    # ── Extensions ──────────────────────────────────────
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    limiter.init_app(app)
    # Import the chat handlers BEFORE init_app: Flask-SocketIO only remembers handlers
    # that exist before the server is created.
    from backend import sockets  # noqa: F401
    socketio.init_app(app, async_mode='threading',
                      cors_allowed_origins=app.config['SOCKETIO_CORS_ORIGINS'])

    # Import models so Flask-Migrate can see every table.
    from backend.models import models  # noqa: F401

    # ── Blueprints ──────────────────────────────────────
    from backend.routes.appointments import appointments_bp
    from backend.routes.auth import auth_bp
    from backend.routes.consultations import consultations_bp
    from backend.routes.doctors import doctors_bp
    from backend.routes.patients import patients_bp
    for bp in (auth_bp, patients_bp, doctors_bp, appointments_bp, consultations_bp):
        app.register_blueprint(bp)

    from backend.cli import register_cli
    register_cli(app)

    @app.context_processor
    def inject_flags():
        # True only outside production: shows development helpers (OTP hint, demo button)
        return {'demo_tools': not app.config['IS_PRODUCTION']}

    register_pages(app)
    register_error_handlers(app)
    register_security_headers(app)
    return app


# ── Pages ───────────────────────────────────────────────
def register_pages(app):
    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/register')
    def register():
        return render_template('register.html')

    @app.route('/login')
    def login_page():
        return render_template('login.html')

    @app.route('/patient/dashboard')
    def patient_dashboard():
        if session.get('user_type') != 'patient':
            return redirect('/login?type=patient')
        return render_template('patient_dashboard.html')

    @app.route('/doctor/dashboard')
    def doctor_dashboard():
        if session.get('user_type') != 'doctor':
            return redirect('/login?type=doctor')
        return render_template('doctor_dashboard.html')

    @app.route('/api/health')
    def health():
        try:
            db.session.execute(text('SELECT 1'))
            return jsonify({'status': 'ok', 'app': 'ConsultCare', 'database': 'mysql'})
        except Exception:
            app.logger.exception('Health check: database unreachable')
            return jsonify({'status': 'error', 'app': 'ConsultCare',
                            'database': 'unreachable'}), 503


# ── Errors: JSON for /api, never leak internal details ──
def register_error_handlers(app):
    def wants_json():
        return request.path.startswith('/api/')

    @app.errorhandler(ApiError)
    def handle_api_error(e):
        db.session.rollback()
        return jsonify({'success': False, 'message': e.message}), e.status

    @app.errorhandler(CSRFError)
    def handle_csrf(e):
        return jsonify({'success': False,
                        'message': 'Security token missing or expired. Please refresh the page.'}), 400

    @app.errorhandler(RateLimitExceeded)
    def handle_rate_limit(e):
        return jsonify({'success': False,
                        'message': 'Too many requests. Please wait a minute and try again.'}), 429

    @app.errorhandler(HTTPException)
    def handle_http(e):
        if wants_json():
            return jsonify({'success': False, 'message': e.description or e.name}), e.code
        if e.code == 404:
            return render_template('index.html'), 404
        return e

    @app.errorhandler(Exception)
    def handle_unexpected(e):
        db.session.rollback()
        app.logger.exception('Unhandled error')
        if wants_json():
            return jsonify({'success': False,
                            'message': 'Something went wrong on the server. Please try again.'}), 500
        return 'Something went wrong on the server.', 500


# ── Security headers ────────────────────────────────────
def register_security_headers(app):
    @app.after_request
    def add_headers(response):
        response.headers.setdefault('X-Content-Type-Options', 'nosniff')
        response.headers.setdefault('X-Frame-Options', 'DENY')
        response.headers.setdefault('Referrer-Policy', 'same-origin')
        if request.path.startswith('/api/'):
            response.headers['Cache-Control'] = 'no-store'   # patient data must not be cached
        return response
