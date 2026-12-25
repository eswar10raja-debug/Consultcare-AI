
# backend/routes/consultations.py

import os
from datetime import timedelta

from flask import Blueprint, jsonify, session

from livekit import api

from backend.models.models import Appointment
from backend.utils.auth import role_required
from backend.utils.validation import ApiError

consultations_bp = Blueprint(
    'consultations', __name__, url_prefix='/api/consultations'
)


@consultations_bp.route('/<appointment_id>/livekit-token', methods=['POST'])
@role_required('patient', 'doctor')
def generate_livekit_token(appointment_id):

    user_type = session['user_type']
    user_id = session['user_id']

    apt = Appointment.query.filter_by(
        appointment_id=appointment_id
    ).first()

    if not apt:
        raise ApiError('Appointment not found', 404)

    # Verify appointment ownership
    if user_type == 'patient' and apt.patient_id != user_id:
        raise ApiError('Access denied', 403)

    if user_type == 'doctor' and apt.doctor_id != user_id:
        raise ApiError('Access denied', 403)

    # Only confirmed online consultations can be joined
    if apt.mode != 'online':
        raise ApiError('This is not an online appointment')

    if apt.status not in ('confirmed', 'rescheduled'):
        raise ApiError('Appointment is not ready for consultation')

    api_key = os.getenv('LIVEKIT_API_KEY')
    api_secret = os.getenv('LIVEKIT_API_SECRET')
    livekit_url = os.getenv('LIVEKIT_URL')

    if not api_key or not api_secret or not livekit_url:
        raise ApiError('LiveKit configuration is missing', 503)

    room_name = f'consult-{apt.appointment_id}'

    # Use an opaque identity rather than a patient's real name.
    identity = f'{user_type}-{user_id}-{apt.appointment_id}'

    token = (
        api.AccessToken(api_key, api_secret)
        .with_identity(identity)
        .with_name(user_type.title())
        .with_ttl(timedelta(minutes=60))
        .with_grants(
            api.VideoGrants(
                room_join=True,
                room=room_name,
                can_publish=True,
                can_subscribe=True,
                can_publish_data=False
            )
        )
        .to_jwt()
    )

    return jsonify({
        'success': True,
        'token': token,
        'server_url': livekit_url,
        'room_name': room_name
    })
