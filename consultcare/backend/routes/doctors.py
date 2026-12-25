# backend/routes/doctors.py
# Doctor dashboard: profile, search, appointments, patient view, AI analysis,
# prescriptions, notifications.

from datetime import date

from flask import Blueprint, jsonify, request, send_file, session
from sqlalchemy.exc import IntegrityError

from backend.extensions import db
from backend.models.models import (
    ACTIVE_APPOINTMENT_STATUSES, APPOINTMENT_STATUSES, Appointment, Doctor, MedicalRecord,
    Notification, Patient, Prescription,
)
from backend.routes.appointments import booked_times, doctor_slots_for
from backend.services.ai_service import ai_service
from backend.services.stage2_service import stage2_service
from backend.services.db_service import generate_prescription_id, generate_record_id
from backend.services.nlp_service import nlp_service
from backend.services.pdf_service import generate_prescription_pdf
from backend.utils.auth import require_doctor_patient_access, role_required
from backend.utils.validation import (
    ApiError, escape_like, json_body, parse_date, text_field, validate_availability,
    validate_consultation_mode, validate_medicines, validate_symptom_list, validate_time_slot,
)

doctors_bp = Blueprint('doctors', __name__, url_prefix='/api/doctors')

# status a doctor may move an appointment to, depending on the current status
STATUS_TRANSITIONS = {
    'pending': {'confirmed', 'rejected', 'rescheduled'},
    'confirmed': {'completed', 'rescheduled', 'rejected'},
    'rescheduled': {'confirmed', 'completed', 'rejected'},
}


def _get_patient_or_404(patient_id):
    patient = Patient.query.filter_by(patient_id=patient_id).first()
    if not patient:
        raise ApiError('Patient not found', 404)
    return patient


# ─────────────────────────────────────────────
# PROFILE / SEARCH
# ─────────────────────────────────────────────
@doctors_bp.route('/profile', methods=['GET'])
@role_required('doctor')
def get_profile():
    doctor = Doctor.query.filter_by(doctor_id=session['user_id']).first()
    if not doctor:
        raise ApiError('Doctor not found', 404)
    return jsonify({'success': True, 'doctor': doctor.to_dict()})


@doctors_bp.route('/search', methods=['GET'])
def search_doctors():
    query = Doctor.query
    specialization = request.args.get('specialization', '').strip()[:100]
    location = request.args.get('location', '').strip()[:100]
    if specialization:
        query = query.filter(Doctor.specialization.ilike(f'%{escape_like(specialization)}%', escape='\\'))
    if location:
        query = query.filter(Doctor.location.ilike(f'%{escape_like(location)}%', escape='\\'))
    doctors = query.order_by(Doctor.name).all()
    return jsonify({'success': True, 'doctors': [d.to_dict() for d in doctors]})


# ─────────────────────────────────────────────
# APPOINTMENTS
# ─────────────────────────────────────────────
@doctors_bp.route('/appointments', methods=['GET'])
@role_required('doctor')
def get_appointments():
    status = request.args.get('status', '').strip()
    query = Appointment.query.filter_by(doctor_id=session['user_id'])
    if status:
        if status not in APPOINTMENT_STATUSES:
            raise ApiError('Invalid status filter')
        query = query.filter_by(status=status)
    rows = query.order_by(Appointment.date.desc(), Appointment.time.desc()).all()
    result = []
    for apt in rows:
        item = apt.to_dict()
        item['patient_name'] = apt.patient.name
        item['patient_age'] = apt.patient.age
        result.append(item)
    return jsonify({'success': True, 'appointments': result})


@doctors_bp.route('/appointments/<appointment_id>', methods=['PUT'])
@role_required('doctor')
def update_appointment(appointment_id):
    data = json_body()
    new_status = data.get('status')
    allowed_targets = {'confirmed', 'rejected', 'completed', 'rescheduled'}
    if new_status not in allowed_targets:
        raise ApiError(f'Invalid status. Use one of: {sorted(allowed_targets)}')

    apt = Appointment.query.filter_by(
        appointment_id=appointment_id, doctor_id=session['user_id']).first()
    if not apt:
        raise ApiError('Appointment not found', 404)
    if new_status not in STATUS_TRANSITIONS.get(apt.status, set()):
        raise ApiError(f"Cannot change a '{apt.status}' appointment to '{new_status}'")

    if new_status == 'rescheduled':
        day = parse_date(text_field(data, 'new_date', 10, label='new_date'))
        slot = validate_time_slot(text_field(data, 'new_time', 5, label='new_time'))
        if day < date.today():
            raise ApiError('New date cannot be in the past')
        doctor = Doctor.query.filter_by(doctor_id=session['user_id']).first()
        if slot not in doctor_slots_for(doctor, day):
            raise ApiError('This time is not in your availability')
        if slot in booked_times(doctor.doctor_id, day):
            raise ApiError('This time slot is already booked')
        apt.date, apt.time = day, slot

    apt.set_status(new_status)
    db.session.add(Notification(
        recipient_id=apt.patient_id, recipient_type='patient', type='appointment_update',
        message=f'Your appointment {apt.appointment_id} has been {new_status}.'))
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError('This time slot is already booked')
    return jsonify({'success': True, 'message': f'Appointment {new_status} successfully'})


@doctors_bp.route('/availability', methods=['PUT'])
@role_required('doctor')
def update_availability():
    data = json_body()
    availability = validate_availability(data.get('availability'))
    doctor = Doctor.query.filter_by(doctor_id=session['user_id']).first()
    doctor.availability = availability
    db.session.commit()
    return jsonify({'success': True, 'message': 'Availability updated'})


# ─────────────────────────────────────────────
# PATIENT FILE (only patients who booked with this doctor)
# ─────────────────────────────────────────────
@doctors_bp.route('/patient/<patient_id>', methods=['GET'])
@role_required('doctor')
def get_patient_for_doctor(patient_id):
    patient_id = patient_id.strip().upper()
    _get_patient_or_404(patient_id)
    require_doctor_patient_access(session['user_id'], patient_id)
    patient = _get_patient_or_404(patient_id)

    records = (MedicalRecord.query.filter_by(patient_id=patient_id)
               .order_by(MedicalRecord.created_at.desc()).all())
    appointments = (Appointment.query.filter_by(patient_id=patient_id, doctor_id=session['user_id'])
                    .order_by(Appointment.date.desc()).limit(5).all())
    prescriptions = (Prescription.query.filter_by(patient_id=patient_id)
                     .order_by(Prescription.created_at.desc()).limit(5).all())
    return jsonify({
        'success': True,
        'patient': patient.to_dict(),
        'records': [r.to_dict() for r in records],
        'appointments': [a.to_dict() for a in appointments],
        'prescriptions': [p.to_dict() for p in prescriptions],
    })


# ─────────────────────────────────────────────
# NLP: process a speech transcript (Tamil + English)
# ─────────────────────────────────────────────
@doctors_bp.route('/speech/process', methods=['POST'])
@role_required('doctor')
def process_speech():
    data = json_body()
    raw_text = text_field(data, 'text', 5000, label='Text')
    result = nlp_service.process(raw_text)
    return jsonify({
        'success': True,
        'original_text': raw_text,
        'normalized_text': result['normalized_text'],
        'detected_language': result['detected_language'],
        'language_label': nlp_service.get_language_summary(raw_text),
        'has_tamil': result['has_tamil'],
        'has_english': result['has_english'],
        'symptoms': result['symptoms'],
        'symptom_confidences': result['symptom_confidences'],
        'word_count': result['word_count'],
        'storage_text': nlp_service.normalize_for_storage(raw_text),
    })


# ─────────────────────────────────────────────
# AI: consultation text -> symptoms -> disease prediction
# (decision support only - not a medical diagnosis)
# ─────────────────────────────────────────────
@doctors_bp.route('/ai/analyze', methods=['POST'])
@role_required('doctor')
def ai_analyze():
    data = json_body()
    text = text_field(data, 'text', 5000, required=False, label='Text')
    patient_id = text_field(data, 'patient_id', 32, required=False, label='patient_id').upper()
    manual_symptoms = validate_symptom_list(data.get('manual_symptoms'))

    if not text and not manual_symptoms:
        raise ApiError('Consultation text or symptoms required')
    if patient_id:
        _get_patient_or_404(patient_id)
        require_doctor_patient_access(session['user_id'], patient_id)

    nlp_result = nlp_service.process(text) if text else None
    normalized_text = nlp_result['normalized_text'] if nlp_result else ''
    detected_language = nlp_result['detected_language'] if nlp_result else 'english'

    extracted = list(nlp_result['symptoms']) if nlp_result else []
    if normalized_text:
        for s in ai_service.extract_symptoms(normalized_text):
            if s not in extracted:
                extracted.append(s)
    all_symptoms = list(dict.fromkeys(extracted + manual_symptoms))   # keeps order, removes duplicates

    if not all_symptoms:
        return jsonify({
            'success': False,
            'message': 'No symptoms could be extracted. Try speaking more clearly or add symptoms manually.',
            'detected_language': detected_language,
            'normalized_text': normalized_text,
        }), 400

    # Stage 1 uses current symptoms; Stage 2 uses prior doctor records.
    stage1_predictions = ai_service.predict_disease(all_symptoms)
    predictions = stage1_predictions
    prediction_stage = 'stage1'
    past_symptoms = []
    history_count = 0
    if patient_id:
        # Only authorized patient records, newest first. No current unsaved visit.
        history = MedicalRecord.query.filter_by(patient_id=patient_id).order_by(
            MedicalRecord.created_at.desc(), MedicalRecord.id.desc()).all()
        history_count = len(history)
        for record in history[:3]:
            if isinstance(record.symptoms, list):
                past_symptoms.extend(str(x) for x in record.symptoms if isinstance(x, str))
        past_symptoms = list(dict.fromkeys(past_symptoms))
        stage2_predictions = stage2_service.predict(all_symptoms, history)
        if stage2_predictions:
            predictions = stage2_predictions
            prediction_stage = 'stage2'
    if not predictions:
        return jsonify({
            'success': False,
            'message': 'No supported symptoms could be mapped to the Stage 1 model features. Please review or add symptoms manually.',
            'unmapped_symptoms': ai_service.last_unmapped_symptoms,
        }), 400
    return jsonify({
        'success': True,
        'extracted_symptoms': all_symptoms,
        'past_symptoms': past_symptoms,
        'prediction_stage': prediction_stage,
        'history_count': history_count,
        'stage1_predictions': [{'disease': d, 'confidence': c, 'rank': i + 1}
                               for i, (d, c) in enumerate(stage1_predictions)],
        'predictions': [{'disease': d, 'confidence': c, 'rank': i + 1}
                        for i, (d, c) in enumerate(predictions)],
        'review_notes': ai_service.get_review_notes(predictions),
        'unmapped_symptoms': ai_service.last_unmapped_symptoms,
        'prediction_note': 'Displayed percentages are uncalibrated model scores, not medical probabilities.',
        'disclaimer': ('Experimental AI decision support only. Synthetic training data was used; '
                       'these suggestions are not a diagnosis and require doctor review.'),
        'nlp': {
            'detected_language': detected_language,
            'language_label': nlp_service.get_language_summary(text) if text else 'English',
            'normalized_text': normalized_text,
            'has_tamil': nlp_result['has_tamil'] if nlp_result else False,
            'symptom_confidences': nlp_result['symptom_confidences'] if nlp_result else {},
        },
    })


# ─────────────────────────────────────────────
# PRESCRIPTION DRAFT (doctor must review before saving)
# ─────────────────────────────────────────────
@doctors_bp.route('/prescription/draft', methods=['POST'])
@role_required('doctor')
def generate_prescription_draft():
    data = json_body()
    patient_id = text_field(data, 'patient_id', 32, label='patient_id').upper()
    disease = text_field(data, 'disease', 150, label='Disease')
    symptoms = validate_symptom_list(data.get('symptoms'))

    patient = _get_patient_or_404(patient_id)
    require_doctor_patient_access(session['user_id'], patient_id)

    draft = ai_service.generate_prescription_draft(
        disease=disease, symptoms=symptoms,
        patient_name=patient.name, doctor_name=session['user_name'])
    draft['patient_id'] = patient_id
    draft['doctor_id'] = session['user_id']
    return jsonify({'success': True, 'prescription_draft': draft})


# ─────────────────────────────────────────────
# SAVE FINAL PRESCRIPTION (creates record + prescription + completes appointment)
# ─────────────────────────────────────────────
@doctors_bp.route('/prescription/save', methods=['POST'])
@role_required('doctor')
def save_prescription():
    data = json_body()
    patient_id = text_field(data, 'patient_id', 32, label='patient_id').upper()
    disease = text_field(data, 'disease', 150, label='Disease')
    symptoms = validate_symptom_list(data.get('symptoms'))
    medicines = validate_medicines(data.get('medicines', []))
    instructions = text_field(data, 'general_instructions', 2000, required=False, label='Instructions')
    mode = validate_consultation_mode(data.get('consultation_mode') or 'offline')
    notes = text_field(data, 'consultation_notes', 5000, required=False, label='Consultation notes')
    appointment_id = text_field(data, 'appointment_id', 32, required=False, label='appointment_id')

    patient = _get_patient_or_404(patient_id)
    doctor_id = session['user_id']
    require_doctor_patient_access(doctor_id, patient_id)

    apt = None
    if appointment_id:
        apt = Appointment.query.filter_by(
            appointment_id=appointment_id, doctor_id=doctor_id, patient_id=patient_id).first()
        if not apt or apt.status not in ACTIVE_APPOINTMENT_STATUSES:
            raise ApiError('No open appointment with this ID for this patient', 404)

    record = MedicalRecord(
        record_id=generate_record_id(), patient_id=patient_id, doctor_id=doctor_id,
        symptoms=symptoms, disease=disease,
        prescription={'medicines': medicines, 'instructions': instructions},
        consultation_mode=mode, consultation_notes=notes)
    db.session.add(record)
    rx = Prescription(
        prescription_id=generate_prescription_id(), record_id=record.record_id,
        patient_id=patient_id, doctor_id=doctor_id, disease=disease,
        medicines=medicines, general_instructions=instructions)
    db.session.add(rx)
    if apt:
        apt.set_status('completed')
    db.session.add(Notification(
        recipient_id=patient_id, recipient_type='patient', type='prescription_ready',
        prescription_id=rx.prescription_id,
        message=(f'Your prescription ({rx.prescription_id}) from Dr. {session["user_name"]} '
                 f'is ready. Diagnosis: {disease}')))
    db.session.commit()

    return jsonify({'success': True, 'message': 'Prescription saved successfully',
                    'prescription_id': rx.prescription_id, 'record_id': record.record_id,
                    'patient_name': patient.name})


# ─────────────────────────────────────────────
# PRESCRIPTIONS WRITTEN BY THIS DOCTOR  (new: replaces the old placeholder page)
# ─────────────────────────────────────────────
@doctors_bp.route('/prescriptions', methods=['GET'])
@role_required('doctor')
def list_prescriptions():
    rows = (Prescription.query.filter_by(doctor_id=session['user_id'])
            .order_by(Prescription.created_at.desc()).limit(100).all())
    return jsonify({'success': True, 'prescriptions': [p.to_dict() for p in rows]})


@doctors_bp.route('/prescription/<prescription_id>/download', methods=['GET'])
@role_required('doctor')
def download_prescription(prescription_id):
    rx = Prescription.query.filter_by(prescription_id=prescription_id).first()
    if not rx:
        raise ApiError('Prescription not found', 404)
    if rx.doctor_id != session['user_id']:
        require_doctor_patient_access(session['user_id'], rx.patient_id)
    pdf_buffer = generate_prescription_pdf(rx.to_dict())
    return send_file(pdf_buffer, mimetype='application/pdf', as_attachment=True,
                     download_name=f'prescription_{prescription_id}.pdf')


# ─────────────────────────────────────────────
# NOTIFICATIONS  (new: doctors had notifications stored but no way to read them)
# ─────────────────────────────────────────────
@doctors_bp.route('/notifications', methods=['GET'])
@role_required('doctor')
def get_notifications():
    rows = (Notification.query
            .filter_by(recipient_id=session['user_id'], recipient_type='doctor')
            .order_by(Notification.created_at.desc()).limit(20).all())
    return jsonify({'success': True, 'notifications': [n.to_dict() for n in rows]})
