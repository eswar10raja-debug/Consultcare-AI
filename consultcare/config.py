# config.py
# All settings come from environment variables (loaded from the .env file).
# No passwords or secret keys are written in the code.

import os
from datetime import timedelta

from dotenv import load_dotenv
from sqlalchemy.engine import URL

load_dotenv()


class ConfigError(RuntimeError):
    """Raised when a required setting is missing from .env."""


def _require(name):
    value = os.getenv(name)
    if value is None or value.strip() == '':
        raise ConfigError(
            f"Missing required setting '{name}'. "
            "Copy .env.example to .env and fill in your values."
        )
    return value


def _as_bool(name, default):
    return os.getenv(name, str(default)).strip().lower() in ('1', 'true', 'yes', 'on')


def build_database_uri():
    """Build the MySQL connection URL from DB_* variables.

    URL.create() safely handles special characters (@, #, / ...) in passwords.
    """
    if 'DB_PASSWORD' not in os.environ:
        raise ConfigError(
            "Missing required setting 'DB_PASSWORD'. "
            "Copy .env.example to .env and fill in your values."
        )
    url = URL.create(
        drivername='mysql+pymysql',
        username=_require('DB_USER'),
        password=os.environ['DB_PASSWORD'],
        host=os.getenv('DB_HOST', '127.0.0.1'),
        port=int(os.getenv('DB_PORT', '3306')),
        database=_require('DB_NAME'),
        query={'charset': 'utf8mb4'},
    )
    return url.render_as_string(hide_password=False)


def build_database_engine_options():
    """Build SQLAlchemy/PyMySQL engine options, including optional verified TLS."""
    ssl_ca = os.getenv('DB_SSL_CA', '').strip()
    engine_options = {
        'pool_pre_ping': True,   # reconnect automatically if MySQL closed the connection
        'pool_recycle': 280,
    }

    if ssl_ca:
        if not os.path.isabs(ssl_ca):
            ssl_ca = os.path.abspath(os.path.join(os.path.dirname(__file__), ssl_ca))
        if not os.path.isfile(ssl_ca):
            raise ConfigError(
                "DB_SSL_CA does not point to an existing certificate file."
            )

        engine_options['connect_args'] = {
            'ssl': {
                'ca': ssl_ca,
                'check_hostname': True,
                'cert_reqs': 'required',
            },
        }

    return engine_options


class Config:
    """Settings used for development and production."""

    def __init__(self):
        self.APP_ENV = os.getenv('APP_ENV', 'development').lower()
        self.IS_PRODUCTION = self.APP_ENV == 'production'

        secret = _require('SECRET_KEY')
        if len(secret) < 16:
            raise ConfigError('SECRET_KEY must be at least 16 characters long.')
        self.SECRET_KEY = secret

        self.SQLALCHEMY_DATABASE_URI = build_database_uri()
        self.SQLALCHEMY_ENGINE_OPTIONS = build_database_engine_options()
        self.SQLALCHEMY_TRACK_MODIFICATIONS = False

        # Sessions / cookies
        self.SESSION_COOKIE_HTTPONLY = True
        self.SESSION_COOKIE_SAMESITE = 'Lax'
        self.SESSION_COOKIE_SECURE = self.IS_PRODUCTION  # needs HTTPS in production
        self.PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

        # Request limits
        self.MAX_CONTENT_LENGTH = 1 * 1024 * 1024  # 1 MB

        # CSRF
        self.WTF_CSRF_ENABLED = True
        self.WTF_CSRF_TIME_LIMIT = None  # token lasts as long as the session

        # Rate limiting
        self.RATELIMIT_ENABLED = _as_bool('RATELIMIT_ENABLED', True)
        self.RATELIMIT_STORAGE_URI = os.getenv('RATELIMIT_STORAGE_URI', 'memory://')

        # OTP
        self.OTP_DELIVERY = os.getenv('OTP_DELIVERY', 'console').lower()
        self.OTP_EXPIRY_MINUTES = int(os.getenv('OTP_EXPIRY_MINUTES', '10'))
        self.OTP_MAX_ATTEMPTS = int(os.getenv('OTP_MAX_ATTEMPTS', '5'))

        # Socket.IO: empty = same-origin only (safest)
        origins = os.getenv('SOCKETIO_CORS_ORIGINS', '').strip()
        self.SOCKETIO_CORS_ORIGINS = [o.strip() for o in origins.split(',') if o.strip()] or None


class TestingConfig(Config):
    """Settings used by the automated tests (still uses MySQL)."""

    __test__ = False   # tells pytest this is not a test class

    def __init__(self):
        super().__init__()
        self.APP_ENV = 'testing'
        self.IS_PRODUCTION = False
        self.TESTING = True
        self.WTF_CSRF_ENABLED = False
        self.RATELIMIT_ENABLED = False
        self.SESSION_COOKIE_SECURE = False


CONFIGS = {
    'default': Config,
    'testing': TestingConfig,
}
