# backend/routes/appointments.py
# Booking, free slots, and cancelling appointments.

from datetime import date

from flask import Blueprint, jsonify, request, session
from sqlalchemy.exc import IntegrityError

from backend.extensions import db
from backend.models.models import ACTIVE_APPOINTMENT_STATUSES, Appointment, Doctor, Notification
from backend.services.db_service import generate_appointment_id
from backend.utils.auth import role_required
from backend.utils.validation import (
    ApiError, json_body, parse_date, text_field, validate_mode, validate_time_slot,
)

appointments_bp = Blueprint('appointments', __name__, url_prefix='/api/appointments')


def doctor_slots_for(doctor, day):
    """Times the doctor works on this date (from their weekly availability)."""
    return (doctor.availability or {}).get(day.strftime('%A').lower(), [])


def booked_times(doctor_id, day):
    rows = (db.session.query(Appointment.time)
            .filter(Appointment.doctor_id == doctor_id, Appointment.date == day,
                    Appointment.status.in_(ACTIVE_APPOINTMENT_STATUSES)).all())
    return [r[0] for r in rows]


# ─────────────────────────────────────────────
# BOOK APPOINTMENT
# ─────────────────────────────────────────────
@appointments_bp.route('/book', methods=['POST'])
@role_required('patient')
def book_appointment():
    data = json_body()
    doctor_id = text_field(data, 'doctor_id', 32, label='doctor_id').upper()
    day = parse_date(text_field(data, 'date', 10, label='date'))
    slot = validate_time_slot(text_field(data, 'time', 5, label='time'))
    mode = validate_mode(text_field(data, 'mode', 10, label='mode'))
    reason = text_field(data, 'reason', 500, required=False, label='Reason')

    if day < date.today():
        raise ApiError('Appointment date cannot be in the past')

    doctor = Doctor.query.filter_by(doctor_id=doctor_id).first()
    if not doctor:
        raise ApiError('Doctor not found', 404)
    if slot not in doctor_slots_for(doctor, day):
        raise ApiError('The doctor is not available at this time')

    apt = Appointment(appointment_id=generate_appointment_id(), patient_id=session['user_id'],
                      doctor_id=doctor.doctor_id, date=day, time=slot, mode=mode, reason=reason)
    apt.set_status('pending')
    db.session.add(apt)
    db.session.add(Notification(
        recipient_id=session['user_id'], recipient_type='patient', type='appointment_booked',
        message=(f'Appointment {apt.appointment_id} booked with Dr. {doctor.name} '
                 f'on {day.isoformat()} at {slot}.')))
    db.session.add(Notification(
        recipient_id=doctor.doctor_id, recipient_type='doctor', type='new_appointment',
        message=(f'New appointment request ({apt.appointment_id}) from patient '
                 f'{session["user_id"]} on {day.isoformat()} at {slot}.')))
    try:
        db.session.commit()   # the unique constraint stops two people booking the same slot
    except IntegrityError:
        db.session.rollback()
        raise ApiError('This time slot is already booked')

    return jsonify({'success': True, 'message': 'Appointment booked successfully',
                    'appointment_id': apt.appointment_id})


# ─────────────────────────────────────────────
# FREE SLOTS FOR A DOCTOR ON A DATE
# ─────────────────────────────────────────────
@appointments_bp.route('/slots', methods=['GET'])
def get_available_slots():
    doctor_id = request.args.get('doctor_id', '').strip().upper()
    if not doctor_id or not request.args.get('date'):
        raise ApiError('doctor_id and date required')
    day = parse_date(request.args['date'])

    doctor = Doctor.query.filter_by(doctor_id=doctor_id).first()
    if not doctor:
        raise ApiError('Doctor not found', 404)

    taken = booked_times(doctor.doctor_id, day)
    free = [s for s in doctor_slots_for(doctor, day) if s not in taken]
    return jsonify({'success': True, 'available_slots': free, 'booked_slots': taken})


# ─────────────────────────────────────────────
# CANCEL APPOINTMENT (patient)
# ─────────────────────────────────────────────
@appointments_bp.route('/<appointment_id>/cancel', methods=['PUT'])
@role_required('patient')
def cancel_appointment(appointment_id):
    apt = Appointment.query.filter_by(
        appointment_id=appointment_id, patient_id=session['user_id']).first()
    if not apt or apt.status not in ACTIVE_APPOINTMENT_STATUSES:
        raise ApiError('Appointment not found or cannot be cancelled', 404)
    apt.set_status('cancelled')
    db.session.add(Notification(
        recipient_id=apt.doctor_id, recipient_type='doctor', type='appointment_cancelled',
        message=f'Appointment {apt.appointment_id} was cancelled by the patient.'))
    db.session.commit()
    return jsonify({'success': True, 'message': 'Appointment cancelled'})
