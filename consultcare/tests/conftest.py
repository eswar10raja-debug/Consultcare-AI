# tests/conftest.py
# Tests run against a REAL MySQL database (the same type you use in production).
# Safety: they only run if DB_NAME ends with "_test", because every test wipes the tables.
#
# One-time setup (MySQL Workbench or terminal):
#   CREATE DATABASE consultcare_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
#   GRANT ALL ON consultcare_test.* TO 'consultcare_user'@'localhost';
# Then set DB_NAME=consultcare_test in the environment (or a .env.test-style shell session).

import os
from datetime import date, timedelta

import pytest

from backend import create_app
from backend.extensions import db
from backend.models.models import Appointment, Doctor, Patient

if not os.getenv('DB_NAME', '').endswith('_test'):
    pytest.exit("Refusing to run: set DB_NAME to a database whose name ends with '_test'.",
                returncode=2)

ALL_DAYS = {d: ['09:00', '10:00', '11:00', '14:00'] for d in
            ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')}
PASSWORD = 'Passw0rd123'


@pytest.fixture(scope='session')
def app():
    app = create_app('testing')
    with app.app_context():
        db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture(autouse=True)
def clean_db(app):
    """Empty every table before each test."""
    with app.app_context():
        db.session.remove()
        db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 0'))
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.execute(db.text('SET FOREIGN_KEY_CHECKS = 1'))
        db.session.commit()
    yield


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def make_client(app):
    return app.test_client      # call it to get a fresh browser with its own cookies


def _create_patient(app, patient_id, phone):
    with app.app_context():
        p = Patient(patient_id=patient_id, name='Test Patient', age=30,
                    dob=date.today().replace(year=date.today().year - 30),
                    gender='Male', phone=phone, location='Chennai')
        p.set_password(PASSWORD)
        db.session.add(p)
        db.session.commit()


@pytest.fixture
def patients(app):
    _create_patient(app, 'PAT-A', '9000000001')
    _create_patient(app, 'PAT-B', '9000000002')


@pytest.fixture
def doctors(app):
    with app.app_context():
        for did, name in (('DOC-1', 'Arjun'), ('DOC-2', 'Priya')):
            d = Doctor(doctor_id=did, name=name, specialization='General Medicine',
                       gender='Male', phone='9800000000', location='Chennai',
                       experience=5, availability=ALL_DAYS)
            d.set_password(PASSWORD)
            db.session.add(d)
        db.session.commit()


def login(client, role, user_id):
    url = f'/api/auth/{role}/login'
    key = 'patient_id' if role == 'patient' else 'doctor_id'
    res = client.post(url, json={key: user_id, 'password': PASSWORD})
    assert res.status_code == 200, res.get_json()
    return client


@pytest.fixture
def patient_a(make_client, patients):
    return login(make_client(), 'patient', 'PAT-A')


@pytest.fixture
def patient_b(make_client, patients):
    return login(make_client(), 'patient', 'PAT-B')


@pytest.fixture
def doctor_1(make_client, doctors):
    return login(make_client(), 'doctor', 'DOC-1')


@pytest.fixture
def doctor_2(make_client, doctors):
    return login(make_client(), 'doctor', 'DOC-2')


def future_date(days=3):
    return (date.today() + timedelta(days=days)).isoformat()


def book(client, doctor_id='DOC-1', day=None, time='10:00', mode='offline'):
    return client.post('/api/appointments/book', json={
        'doctor_id': doctor_id, 'date': day or future_date(), 'time': time,
        'mode': mode, 'reason': 'Fever'})


def appointment_status(app, appointment_id):
    with app.app_context():
        return Appointment.query.filter_by(appointment_id=appointment_id).one().status
