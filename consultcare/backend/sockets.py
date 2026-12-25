# backend/sockets.py
# Real-time consultation chat (Socket.IO).
# Rules: you must be logged in, and you may only join the room of an appointment
# where you are the patient or the doctor. Messages are NOT stored in the database.

from datetime import datetime, timezone

from flask import session
from flask_socketio import emit, join_room, rooms

from backend.extensions import socketio
from backend.models.models import Appointment


def _room_name(appointment_id):
    return f'consult:{appointment_id}'


def _allowed(appointment_id):
    user_type, user_id = session.get('user_type'), session.get('user_id')
    if user_type not in ('patient', 'doctor') or not appointment_id:
        return False
    apt = Appointment.query.filter_by(appointment_id=str(appointment_id)).first()
    if not apt or apt.mode != 'online' or apt.status not in ('confirmed', 'rescheduled'):
        return False
    return (user_type == 'patient' and apt.patient_id == user_id) or \
           (user_type == 'doctor' and apt.doctor_id == user_id)


@socketio.on('join_consultation')
def on_join(data):
    appointment_id = (data or {}).get('appointment_id')
    if not _allowed(appointment_id):
        emit('system_message', {'message': 'Access denied'})
        return
    room = _room_name(appointment_id)
    join_room(room)
    emit('system_message', {'message': 'Joined consultation room'}, room=room)


@socketio.on('send_message')
def on_message(data):
    data = data or {}
    appointment_id = data.get('appointment_id')
    message = str(data.get('message', '')).strip()[:1000]
    room = _room_name(appointment_id)
    if not message or room not in rooms() or not _allowed(appointment_id):
        return
    emit('receive_message', {
        'sender': session.get('user_name'),          # taken from the login session, not from the client
        'sender_type': session.get('user_type'),
        'message': message,
        'timestamp': datetime.now(timezone.utc).isoformat(),
    }, room=room)
