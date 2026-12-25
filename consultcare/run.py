#!/usr/bin/env python3
"""
ConsultCare - start helper.   Usage:  python run.py

What it does, step by step:
  1. checks that your .env file exists and is filled in
  2. checks that MySQL is reachable with your settings
  3. creates / updates the database tables  (flask db upgrade)
  4. starts the web application

Install the packages first:  pip install -r requirements.txt
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def fail(message):
    print(f'\n[STOP] {message}\n')
    sys.exit(1)


def main():
    if not (ROOT / '.env').exists():
        fail('The file ".env" was not found.\n'
             '       Copy ".env.example" to ".env" and fill in your MySQL details and SECRET_KEY.\n'
             '       (See README.md, section 6: Environment variable configuration.)')

    try:
        from sqlalchemy import create_engine, text
        from config import ConfigError, build_database_uri
    except ImportError as exc:
        fail(f'A required package is missing ({exc}).\n'
             '       Run:  pip install -r requirements.txt')

    try:
        engine = create_engine(build_database_uri())
        with engine.connect() as connection:
            connection.execute(text('SELECT 1'))
    except ConfigError as exc:
        fail(str(exc))
    except Exception as exc:
        fail('Could not connect to MySQL.\n'
             f'       Reason: {exc.__class__.__name__}\n'
             '       Check: 1) the MySQL server is running  2) DB_HOST / DB_PORT / DB_USER /\n'
             '       DB_PASSWORD / DB_NAME in .env are correct  3) you created the database\n'
             '       (see sql/create_database.sql and README.md, section 5: MySQL database setup).')

    print('[OK] MySQL connection works.')
    print('[..] Creating / updating database tables ...')
    result = subprocess.run([sys.executable, '-m', 'flask', '--app', 'app', 'db', 'upgrade'], cwd=ROOT)
    if result.returncode != 0:
        fail('Database migration failed. Read the error above.')

    print('[OK] Database is ready. Starting ConsultCare ...')
    subprocess.run([sys.executable, 'app.py'], cwd=ROOT)


if __name__ == '__main__':
    main()
