# backend/routes/auth.py
# Patient registration (with OTP), patient login, doctor login, logout, session check.

from datetime import timedelta

from flask import Blueprint, current_app, jsonify, session
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from backend.extensions import db, limiter
from backend.models.models import OTP, Doctor, Patient, utcnow
from backend.services.db_service import generate_patient_id
from backend.services.otp_service import deliver_otp, generate_otp, hash_otp, verify_hash
from backend.utils.auth import login_user
from backend.utils.validation import (
    ApiError, json_body, text_field, validate_age, validate_dob, validate_gender,
    validate_name, validate_phone,
)

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')

# Same message for "wrong ID" and "wrong password" so attackers cannot guess valid IDs.
BAD_LOGIN = 'Invalid ID or password'


def _password_field(data):
    """Passwords are used exactly as typed (spaces are NOT trimmed)."""
    password = data.get('password')
    if not isinstance(password, str) or not password:
        raise ApiError('Password is required')
    if len(password) > 128:
        raise ApiError(BAD_LOGIN, 401)
    return password


# ─────────────────────────────────────────────
# PATIENT REGISTER - Step 1: validate data and send OTP
# ─────────────────────────────────────────────
@auth_bp.route('/patient/register', methods=['POST'])
@limiter.limit('5 per minute')
def patient_register():
    data = json_body()

    name = validate_name(text_field(data, 'name', 100, label='Name'))
    dob = validate_dob(text_field(data, 'dob', 10, label='Date of birth'))
    age = validate_age(data.get('age'), dob)
    gender = validate_gender(text_field(data, 'gender', 10, label='Gender'))
    phone = validate_phone(text_field(data, 'phone', 20, label='Phone number'))
    location = text_field(data, 'location', 100, label='Location')

    if Patient.query.filter_by(phone=phone).first():
        raise ApiError('Phone number already registered')

    otp = generate_otp()
    message = deliver_otp(phone, otp)   # raises ApiError if delivery is not possible

    OTP.query.filter_by(phone=phone).delete()   # remove old codes for this phone
    db.session.add(OTP(
        phone=phone,
        otp_hash=hash_otp(phone, otp),
        temp_data={
            'name': name, 'age': age, 'dob': dob.isoformat(), 'gender': gender,
            'phone': phone, 'location': location,
            'password_hash': generate_password_hash(dob.strftime('%d%m%Y')),
        },
    ))
    db.session.commit()

    return jsonify({'success': True, 'message': message, 'phone': phone})


# ─────────────────────────────────────────────
# PATIENT REGISTER - Step 2: verify OTP and create the account
# ─────────────────────────────────────────────
@auth_bp.route('/patient/verify-otp', methods=['POST'])
@limiter.limit('10 per minute')
def verify_otp():
    data = json_body()
    phone = validate_phone(text_field(data, 'phone', 20, label='Phone number'))
    otp_input = text_field(data, 'otp', 6, label='OTP')

    otp_row = (OTP.query.filter_by(phone=phone, verified=False)
               .order_by(OTP.created_at.desc()).first())
    if not otp_row:
        raise ApiError('OTP not found. Please register again', 404)

    expiry = timedelta(minutes=current_app.config['OTP_EXPIRY_MINUTES'])
    if utcnow() - otp_row.created_at > expiry:
        db.session.delete(otp_row)
        db.session.commit()
        raise ApiError('OTP expired. Please register again')

    if otp_row.attempts >= current_app.config['OTP_MAX_ATTEMPTS']:
        db.session.delete(otp_row)
        db.session.commit()
        raise ApiError('Too many wrong attempts. Please register again', 429)

    if not verify_hash(phone, otp_input, otp_row.otp_hash):
        otp_row.attempts += 1
        db.session.commit()
        raise ApiError('Invalid OTP')

    info = otp_row.temp_data
    patient = Patient(
        patient_id=generate_patient_id(),
        name=info['name'], age=info['age'],
        dob=validate_dob(info['dob']),
        gender=info['gender'], phone=info['phone'], location=info['location'],
        password_hash=info['password_hash'],
    )
    db.session.add(patient)
    otp_row.verified = True
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError('Phone number already registered', 409)

    return jsonify({
        'success': True,
        'message': 'Registration successful!',
        'patient_id': patient.patient_id,
        'password_hint': 'Log in with your Patient ID and date of birth in DDMMYYYY format.',
    })


# ─────────────────────────────────────────────
# PATIENT LOGIN
# ─────────────────────────────────────────────
@auth_bp.route('/patient/login', methods=['POST'])
@limiter.limit('10 per minute')
def patient_login():
    data = json_body()
    patient_id = text_field(data, 'patient_id', 32, label='Patient ID').upper()
    password = _password_field(data)

    patient = Patient.query.filter_by(patient_id=patient_id).first()
    if not patient or not patient.check_password(password):
        raise ApiError(BAD_LOGIN, 401)

    login_user('patient', patient.patient_id, patient.name)
    return jsonify({'success': True, 'message': f'Welcome back, {patient.name}!',
                    'user': patient.to_dict()})


# ─────────────────────────────────────────────
# DOCTOR LOGIN
# ─────────────────────────────────────────────
@auth_bp.route('/doctor/login', methods=['POST'])
@limiter.limit('10 per minute')
def doctor_login():
    data = json_body()
    doctor_id = text_field(data, 'doctor_id', 32, label='Doctor ID').upper()
    password = _password_field(data)

    doctor = Doctor.query.filter_by(doctor_id=doctor_id).first()
    if not doctor or not doctor.check_password(password):
        raise ApiError(BAD_LOGIN, 401)

    login_user('doctor', doctor.doctor_id, doctor.name)
    return jsonify({'success': True, 'message': f'Welcome, Dr. {doctor.name}!',
                    'user': doctor.to_dict()})


# ─────────────────────────────────────────────
# LOGOUT / SESSION CHECK
# ─────────────────────────────────────────────
@auth_bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out successfully'})


@auth_bp.route('/session', methods=['GET'])
def check_session():
    if 'user_id' in session:
        return jsonify({
            'success': True,
            'user_type': session.get('user_type'),
            'user_id': session.get('user_id'),
            'user_name': session.get('user_name'),
        })
    return jsonify({'success': False, 'message': 'Not logged in'}), 401
