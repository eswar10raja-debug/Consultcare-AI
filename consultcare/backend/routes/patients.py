# backend/routes/patients.py
# Patient dashboard data: profile, appointments, records, prescriptions, ratings, notifications.


from flask import Blueprint, jsonify, send_file, session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from backend.extensions import db
from backend.models.models import (
    Appointment, Doctor, MedicalRecord, Notification, Patient, Prescription, Rating,
)
from backend.services.pdf_service import generate_prescription_pdf
from backend.utils.auth import require_doctor_patient_access, role_required
from backend.utils.validation import ApiError, json_body, text_field

patients_bp = Blueprint('patients', __name__, url_prefix='/api/patients')


# ─────────────────────────────────────────────
# OWN PROFILE
# ─────────────────────────────────────────────
@patients_bp.route('/profile', methods=['GET'])
@role_required('patient')
def get_profile():
    patient = Patient.query.filter_by(patient_id=session['user_id']).first()
    if not patient:
        raise ApiError('Patient not found', 404)
    return jsonify({'success': True, 'patient': patient.to_dict()})


# ─────────────────────────────────────────────
# PATIENT BY ID (a patient sees only themselves; a doctor needs an appointment)
# ─────────────────────────────────────────────
@patients_bp.route('/<patient_id>', methods=['GET'])
@role_required('patient', 'doctor')
def get_patient_by_id(patient_id):
    patient_id = patient_id.upper()
    if session['user_type'] == 'patient' and session['user_id'] != patient_id:
        raise ApiError('Access denied', 403)
    if session['user_type'] == 'doctor':
        require_doctor_patient_access(session['user_id'], patient_id)
    patient = Patient.query.filter_by(patient_id=patient_id).first()
    if not patient:
        raise ApiError('Patient not found', 404)
    return jsonify({'success': True, 'patient': patient.to_dict()})


# ─────────────────────────────────────────────
# APPOINTMENTS / RECORDS / PRESCRIPTIONS (own data only)
# ─────────────────────────────────────────────
@patients_bp.route('/appointments', methods=['GET'])
@role_required('patient')
def get_appointments():
    rows = (Appointment.query.filter_by(patient_id=session['user_id'])
            .order_by(Appointment.date.desc(), Appointment.time.desc()).all())
    result = []
    for apt in rows:
        item = apt.to_dict()
        item['doctor_name'] = apt.doctor.name
        item['doctor_specialization'] = apt.doctor.specialization
        result.append(item)
    return jsonify({'success': True, 'appointments': result})


@patients_bp.route('/records', methods=['GET'])
@role_required('patient')
def get_records():
    rows = (MedicalRecord.query.filter_by(patient_id=session['user_id'])
            .order_by(MedicalRecord.created_at.desc()).all())
    return jsonify({'success': True, 'records': [r.to_dict() for r in rows]})


@patients_bp.route('/prescriptions', methods=['GET'])
@role_required('patient')
def get_prescriptions():
    rows = (Prescription.query.filter_by(patient_id=session['user_id'])
            .order_by(Prescription.created_at.desc()).all())
    return jsonify({'success': True, 'prescriptions': [p.to_dict() for p in rows]})


# ─────────────────────────────────────────────
# DOWNLOAD PRESCRIPTION PDF
# ─────────────────────────────────────────────
@patients_bp.route('/prescriptions/<prescription_id>/download', methods=['GET'])
@role_required('patient', 'doctor')
def download_prescription(prescription_id):
    rx = Prescription.query.filter_by(prescription_id=prescription_id).first()
    if not rx:
        raise ApiError('Prescription not found', 404)
    if session['user_type'] == 'patient' and rx.patient_id != session['user_id']:
        raise ApiError('Access denied', 403)
    if session['user_type'] == 'doctor' and rx.doctor_id != session['user_id']:
        require_doctor_patient_access(session['user_id'], rx.patient_id)

    pdf_buffer = generate_prescription_pdf(rx.to_dict())
    return send_file(pdf_buffer, mimetype='application/pdf', as_attachment=True,
                     download_name=f'prescription_{prescription_id}.pdf')


# ─────────────────────────────────────────────
# RATE DOCTOR (only for your own completed appointments, once each)
# ─────────────────────────────────────────────
@patients_bp.route('/rate-doctor', methods=['POST'])
@role_required('patient')
def rate_doctor():
    data = json_body()
    appointment_id = text_field(data, 'appointment_id', 32, label='appointment_id')
    comment = text_field(data, 'comment', 1000, required=False, label='Comment')
    try:
        score = int(data.get('score'))
    except (TypeError, ValueError):
        raise ApiError('Score must be a number between 1 and 5')
    if score < 1 or score > 5:
        raise ApiError('Score must be between 1 and 5')

    apt = Appointment.query.filter_by(
        appointment_id=appointment_id, patient_id=session['user_id']).first()
    if not apt:
        raise ApiError('Appointment not found', 404)
    if apt.status != 'completed':
        raise ApiError('You can rate a doctor only after the appointment is completed')

    db.session.add(Rating(patient_id=session['user_id'], doctor_id=apt.doctor_id,
                          appointment_id=apt.appointment_id, score=score, comment=comment))
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise ApiError('Already rated this appointment')

    avg, count = db.session.query(func.avg(Rating.score), func.count(Rating.id)).filter(
        Rating.doctor_id == apt.doctor_id).one()
    doctor = Doctor.query.filter_by(doctor_id=apt.doctor_id).first()
    doctor.rating = round(float(avg), 1)
    doctor.rating_count = count
    db.session.commit()
    return jsonify({'success': True, 'message': 'Rating submitted successfully'})


# ─────────────────────────────────────────────
# NOTIFICATIONS
# ─────────────────────────────────────────────
@patients_bp.route('/notifications', methods=['GET'])
@role_required('patient')
def get_notifications():
    rows = (Notification.query
            .filter_by(recipient_id=session['user_id'], recipient_type='patient')
            .order_by(Notification.created_at.desc()).limit(20).all())
    return jsonify({'success': True, 'notifications': [n.to_dict() for n in rows]})
