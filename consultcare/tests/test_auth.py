import pytest

from backend import create_app
from backend.models.models import OTP, Doctor, Patient
from config import TestingConfig
from tests.conftest import PASSWORD, login

REG = {'name': 'Ravi Kumar', 'age': 30, 'dob': '1995-01-01', 'gender': 'Male',
       'phone': '9123456780', 'location': 'Madurai'}


@pytest.fixture
def fixed_otp(monkeypatch):
    monkeypatch.setattr('backend.routes.auth.generate_otp', lambda: '123456')
    monkeypatch.setattr('backend.routes.auth.deliver_otp', lambda phone, otp: 'sent')


def _dob_for_age(age):
    from datetime import date
    return date.today().replace(year=date.today().year - age).isoformat()


def test_full_registration_and_login(client, fixed_otp, app):
    data = dict(REG, dob=_dob_for_age(30))
    assert client.post('/api/auth/patient/register', json=data).status_code == 200
    res = client.post('/api/auth/patient/verify-otp', json={'phone': data['phone'], 'otp': '123456'})
    assert res.status_code == 200, res.get_json()
    pid = res.get_json()['patient_id']

    with app.app_context():
        patient = Patient.query.filter_by(patient_id=pid).one()
        assert patient.password_hash != PASSWORD and patient.password_hash.startswith(('scrypt', 'pbkdf2'))
        assert OTP.query.one().otp_hash != '123456'        # the OTP itself is not stored

    dob_password = data['dob'][8:10] + data['dob'][5:7] + data['dob'][:4]
    res = client.post('/api/auth/patient/login', json={'patient_id': pid, 'password': dob_password})
    assert res.status_code == 200
    assert 'password' not in str(res.get_json()).lower().replace('password_hint', '')
    assert client.get('/api/auth/session').get_json()['user_id'] == pid
    client.post('/api/auth/logout')
    assert client.get('/api/auth/session').status_code == 401


def test_patient_ids_are_sequential(client, fixed_otp):
    patient_ids = []
    for phone in ('9123456780', '9123456781'):
        data = dict(REG, dob=_dob_for_age(30), phone=phone)
        assert client.post('/api/auth/patient/register', json=data).status_code == 200
        res = client.post('/api/auth/patient/verify-otp',
                          json={'phone': phone, 'otp': '123456'})
        assert res.status_code == 200, res.get_json()
        patient_ids.append(res.get_json()['patient_id'])

    assert patient_ids == ['PAT01', 'PAT02']


def test_dob_generates_initial_password(client, fixed_otp):
    data = dict(REG, age=20, dob='2005-12-10')
    assert client.post('/api/auth/patient/register', json=data).status_code == 200
    res = client.post('/api/auth/patient/verify-otp',
                      json={'phone': data['phone'], 'otp': '123456'})
    assert res.status_code == 200, res.get_json()

    login_res = client.post('/api/auth/patient/login', json={
        'patient_id': res.get_json()['patient_id'],
        'password': '10122005',
    })
    assert login_res.status_code == 200


@pytest.mark.parametrize('change,fragment', [
    ({'phone': '123'}, 'Phone'),
    ({'gender': 'Robot'}, 'Gender'),
    ({'dob': '2999-01-01'}, 'future'),
    ({'age': 70}, 'Age does not match'),
    ({'name': ''}, 'Name'),
])
def test_registration_validation(client, fixed_otp, change, fragment):
    data = {**REG, 'dob': _dob_for_age(30), **change}
    res = client.post('/api/auth/patient/register', json=data)
    assert res.status_code == 400
    assert fragment in res.get_json()['message']


def test_duplicate_phone_rejected(client, patients):
    data = dict(REG, dob=_dob_for_age(30), phone='9000000001')
    res = client.post('/api/auth/patient/register', json=data)
    assert res.status_code == 400 and 'already registered' in res.get_json()['message']


def test_wrong_otp_is_limited(client, fixed_otp):
    data = dict(REG, dob=_dob_for_age(30))
    client.post('/api/auth/patient/register', json=data)
    for _ in range(5):
        res = client.post('/api/auth/patient/verify-otp', json={'phone': data['phone'], 'otp': '000000'})
        assert res.status_code == 400
    res = client.post('/api/auth/patient/verify-otp', json={'phone': data['phone'], 'otp': '123456'})
    assert res.status_code == 429        # locked even with the right code


def test_otp_refused_in_production_without_sms(app, monkeypatch):
    monkeypatch.setitem(app.config, 'IS_PRODUCTION', True)
    res = app.test_client().post('/api/auth/patient/register',
                                 json=dict(REG, dob=_dob_for_age(30)))
    assert res.status_code == 503


def test_login_errors_do_not_reveal_which_part_was_wrong(client, patients):
    wrong_id = client.post('/api/auth/patient/login', json={'patient_id': 'NOPE', 'password': PASSWORD})
    wrong_pw = client.post('/api/auth/patient/login', json={'patient_id': 'PAT-A', 'password': 'Wrong12345'})
    assert wrong_id.status_code == wrong_pw.status_code == 401
    assert wrong_id.get_json()['message'] == wrong_pw.get_json()['message']


def test_doctor_login_hides_password(client, doctors, app):
    res = login(client, 'doctor', 'DOC-1')
    body = client.post('/api/auth/doctor/login', json={'doctor_id': 'DOC-1', 'password': PASSWORD}).get_json()
    assert 'password' not in body['user'] and 'password_hash' not in body['user']
    with app.app_context():
        assert Doctor.query.filter_by(doctor_id='DOC-1').one().password_hash != PASSWORD


def test_missing_json_body_is_400_not_500(client):
    res = client.post('/api/auth/patient/login', data='not json', content_type='text/plain')
    assert res.status_code == 400
    assert client.post('/api/auth/doctor/login').status_code == 400


def test_csrf_is_enforced_when_enabled(monkeypatch):
    class CsrfOn(TestingConfig):
        def __init__(self):
            super().__init__()
            self.WTF_CSRF_ENABLED = True
    monkeypatch.setitem(__import__('config').CONFIGS, 'csrf', CsrfOn)
    app = create_app('csrf')
    c = app.test_client()
    body = {'patient_id': 'X', 'password': 'Y'}
    assert c.post('/api/auth/patient/login', json=body).status_code == 400   # no token
    page = c.get('/login').get_data(as_text=True)
    token = page.split('name="csrf-token" content="')[1].split('"')[0]
    res = c.post('/api/auth/patient/login', json=body, headers={'X-CSRFToken': token})
    assert res.status_code == 401        # passed CSRF, failed login (as expected)


def test_dashboards_redirect_when_logged_out(client):
    assert client.get('/patient/dashboard').status_code == 302
    assert client.get('/doctor/dashboard').status_code == 302


def test_api_errors_are_json_and_no_wildcard_cors(client):
    res = client.get('/api/does-not-exist')
    assert res.status_code == 404 and res.get_json()['success'] is False
    assert 'Access-Control-Allow-Origin' not in client.get('/api/health').headers
    assert client.get('/api/health').get_json()['database'] == 'mysql'
