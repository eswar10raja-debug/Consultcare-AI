# backend/utils/validation.py
# Small, reusable input checks. Every function raises ApiError with a clear message.

import re
from datetime import date, datetime

from flask import request


class ApiError(Exception):
    """An error that should be shown to the user as JSON."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def json_body():
    """Return the JSON body as a dict, or raise a clear 400 error."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError('Request body must be valid JSON')
    return data


def text_field(data, name, max_len=100, required=True, label=None):
    label = label or name
    value = data.get(name)
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ApiError(f'{label} is required')
        return ''
    if not isinstance(value, str):
        raise ApiError(f'{label} must be text')
    value = value.strip()
    if len(value) > max_len:
        raise ApiError(f'{label} must be at most {max_len} characters')
    return value


def validate_name(value):
    if len(value) < 2 or not re.fullmatch(r"[A-Za-z\u0B80-\u0BFF .'\-]+", value):
        raise ApiError('Name may contain only letters, spaces, dots, apostrophes and hyphens')
    return value


def validate_phone(value):
    digits = re.sub(r'[\s\-+]', '', value or '')
    if not re.fullmatch(r'\d{10,15}', digits):
        raise ApiError('Phone number must have 10 to 15 digits')
    return digits


def validate_gender(value):
    allowed = {'male': 'Male', 'female': 'Female', 'other': 'Other'}
    if value.lower() not in allowed:
        raise ApiError('Gender must be Male, Female or Other')
    return allowed[value.lower()]


def parse_date(value, label='Date'):
    try:
        return datetime.strptime(value, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        raise ApiError(f'{label} must be in YYYY-MM-DD format')


def validate_dob(value):
    dob = parse_date(value, 'Date of birth')
    today = date.today()
    if dob > today:
        raise ApiError('Date of birth cannot be in the future')
    if age_from_dob(dob) > 120:
        raise ApiError('Date of birth is not valid')
    return dob


def age_from_dob(dob):
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def validate_age(value, dob):
    try:
        age = int(value)
    except (TypeError, ValueError):
        raise ApiError('Age must be a number')
    if age < 0 or age > 120:
        raise ApiError('Age must be between 0 and 120')
    if abs(age - age_from_dob(dob)) > 1:
        raise ApiError('Age does not match the date of birth')
    return age


def validate_password(value):
    if not isinstance(value, str) or len(value) < 8 or len(value) > 128:
        raise ApiError('Password must be 8 to 128 characters long')
    if not (re.search(r'[A-Za-z]', value) and re.search(r'\d', value)):
        raise ApiError('Password must contain at least one letter and one number')
    return value


def validate_time_slot(value):
    if not isinstance(value, str) or not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', value):
        raise ApiError('Time must be in HH:MM format')
    return value


def validate_mode(value):
    if value not in ('online', 'offline'):
        raise ApiError("Mode must be 'online' or 'offline'")
    return value


def validate_consultation_mode(value):
    if value not in ('offline', 'online', 'chat'):
        raise ApiError("Consultation mode must be 'offline', 'online' or 'chat'")
    return value


WEEKDAYS = ('monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday')


def validate_availability(value):
    """Check {"monday": ["09:00", ...], ...} and return a cleaned copy."""
    if not isinstance(value, dict):
        raise ApiError('Availability must be an object like {"monday": ["09:00"]}')
    cleaned = {}
    for day, slots in value.items():
        if day not in WEEKDAYS:
            raise ApiError(f'Unknown day: {day}')
        if not isinstance(slots, list) or len(slots) > 24:
            raise ApiError(f'Slots for {day} must be a list of times')
        cleaned[day] = sorted({validate_time_slot(s) for s in slots})
    return cleaned


def validate_medicines(value):
    """Check the medicine list sent by the doctor and return a cleaned copy."""
    if not isinstance(value, list) or len(value) > 30:
        raise ApiError('Medicines must be a list (maximum 30 items)')
    cleaned = []
    for item in value:
        if not isinstance(item, dict):
            raise ApiError('Each medicine must be an object')
        name = str(item.get('name', '')).strip()
        if not name:
            raise ApiError('Each medicine needs a name')
        cleaned.append({
            'name': name[:150],
            'dosage': str(item.get('dosage', '')).strip()[:100],
            'duration': str(item.get('duration', '')).strip()[:100],
            'instructions': str(item.get('instructions', '')).strip()[:300],
        })
    return cleaned


def validate_symptom_list(value):
    if value is None:
        return []
    if not isinstance(value, list) or len(value) > 50:
        raise ApiError('Symptoms must be a list (maximum 50 items)')
    return [str(s).strip()[:60] for s in value if str(s).strip()]


def escape_like(value):
    """Make user text safe for a SQL LIKE search (so % and _ are normal characters)."""
    return value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
