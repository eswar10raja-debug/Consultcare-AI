# backend/services/db_service.py
# Helpers for creating unique public IDs.

import secrets
from datetime import datetime

from backend.extensions import db


def _unique_id(model, column_name, factory, tries=10):
    """Call factory() until it returns an ID that is not already in the table."""
    column = getattr(model, column_name)
    for _ in range(tries):
        candidate = factory()
        if not db.session.query(model.query.filter(column == candidate).exists()).scalar():
            return candidate
    raise RuntimeError(f'Could not create a unique {column_name}')


def _suffix(length):
    return secrets.token_hex(length)[:length].upper()


def generate_patient_id():
    """Generate sequential patient IDs such as PAT01 and PAT02."""
    from backend.models.models import Patient

    existing_ids = {
        patient_id
        for (patient_id,) in db.session.query(Patient.patient_id).all()
    }
    sequence_numbers = [
        int(patient_id[3:])
        for patient_id in existing_ids
        if patient_id.startswith('PAT') and patient_id[3:].isdigit()
    ]
    next_number = max(sequence_numbers, default=0) + 1
    candidate = f'PAT{next_number:02d}'
    while candidate in existing_ids:
        next_number += 1
        candidate = f'PAT{next_number:02d}'
    return candidate


def generate_appointment_id():
    from backend.models.models import Appointment
    return _unique_id(Appointment, 'appointment_id', lambda: f"APT-{_suffix(8)}")


def generate_record_id():
    from backend.models.models import MedicalRecord
    return _unique_id(MedicalRecord, 'record_id', lambda: f"REC-{_suffix(8)}")


def generate_prescription_id():
    from backend.models.models import Prescription
    return _unique_id(Prescription, 'prescription_id',
                      lambda: f"RX-{datetime.now().strftime('%Y%m')}-{_suffix(6)}")
