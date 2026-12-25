# backend/utils/auth.py
# Login checks and "who may see what" rules.

from functools import wraps

from flask import session

from backend.extensions import db
from backend.models.models import ACTIVE_APPOINTMENT_STATUSES, Appointment
from backend.utils.validation import ApiError

# A doctor may open a patient's file only if that patient has an appointment with them.
DOCTOR_VISIBLE_STATUSES = ACTIVE_APPOINTMENT_STATUSES + ('completed',)


def login_user(user_type, user_id, user_name):
    """Start a fresh session (clearing the old one prevents session fixation)."""
    session.clear()
    session.permanent = True
    session['user_type'] = user_type
    session['user_id'] = user_id
    session['user_name'] = user_name


def role_required(*roles):
    """Decorator: the request must come from a logged-in user with one of these roles."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user_type = session.get('user_type')
            if user_type not in roles:
                if len(roles) == 1:
                    raise ApiError(f'{roles[0].capitalize()} login required', 401)
                raise ApiError('Login required', 401)
            return view(*args, **kwargs)
        return wrapper
    return decorator


def doctor_can_access_patient(doctor_id, patient_id):
    return db.session.query(
        Appointment.query.filter(
            Appointment.doctor_id == doctor_id,
            Appointment.patient_id == patient_id,
            Appointment.status.in_(DOCTOR_VISIBLE_STATUSES),
        ).exists()
    ).scalar()


def require_doctor_patient_access(doctor_id, patient_id):
    if not doctor_can_access_patient(doctor_id, patient_id):
        raise ApiError('Access denied: this patient has no appointment with you', 403)
