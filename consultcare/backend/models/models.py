# backend/models/models.py
# MySQL tables for ConsultCare (Flask-SQLAlchemy).
#
# Tables: patients, doctors, appointments, medical_records, prescriptions,
#         otps, ratings, notifications
#
# Public IDs such as "PAT01" or "DOC01" are kept as unique
# columns, and foreign keys point to them. This keeps the JSON API identical
# to the old version, so the frontend keeps working.

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Index, UniqueConstraint
from werkzeug.security import check_password_hash, generate_password_hash

from backend.extensions import db

ACTIVE_APPOINTMENT_STATUSES = ('pending', 'confirmed', 'rescheduled')
APPOINTMENT_STATUSES = ACTIVE_APPOINTMENT_STATUSES + ('completed', 'rejected', 'cancelled')


def utcnow():
    """Current UTC time as a naive datetime (MySQL DATETIME has no timezone)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(value):
    """Convert date/datetime to a JSON string. Datetimes are UTC, so we add 'Z'."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat() + 'Z'
    return value.isoformat()


# ─────────────────────────────────────────────
# PATIENTS
# ─────────────────────────────────────────────
class Patient(db.Model):
    __tablename__ = 'patients'

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.String(32), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    age = db.Column(db.Integer, nullable=False)
    dob = db.Column(db.Date, nullable=False)
    gender = db.Column(db.String(10), nullable=False)
    phone = db.Column(db.String(15), unique=True, nullable=False)
    location = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint('age >= 0 AND age <= 120', name='ck_patients_age'),
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        # Never include password_hash here.
        return {
            'patient_id': self.patient_id,
            'name': self.name,
            'age': self.age,
            'dob': iso(self.dob),
            'gender': self.gender,
            'phone': self.phone,
            'location': self.location,
            'created_at': iso(self.created_at),
        }


# ─────────────────────────────────────────────
# DOCTORS
# ─────────────────────────────────────────────
class Doctor(db.Model):
    __tablename__ = 'doctors'

    id = db.Column(db.Integer, primary_key=True)
    doctor_id = db.Column(db.String(32), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    specialization = db.Column(db.String(100), nullable=False, index=True)
    gender = db.Column(db.String(10), nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    location = db.Column(db.String(100), nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    experience = db.Column(db.Integer, nullable=False, default=0)
    rating = db.Column(db.Float, nullable=False, default=0.0)
    rating_count = db.Column(db.Integer, nullable=False, default=0)
    # {"monday": ["09:00", "10:00"], ...}
    availability = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'doctor_id': self.doctor_id,
            'name': self.name,
            'specialization': self.specialization,
            'gender': self.gender,
            'phone': self.phone,
            'location': self.location,
            'experience': self.experience,
            'rating': self.rating,
            'rating_count': self.rating_count,
            'availability': self.availability or {},
            'created_at': iso(self.created_at),
        }


# ─────────────────────────────────────────────
# APPOINTMENTS
# ─────────────────────────────────────────────
class Appointment(db.Model):
    __tablename__ = 'appointments'

    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.String(32), unique=True, nullable=False)
    patient_id = db.Column(db.String(32), db.ForeignKey('patients.patient_id'), nullable=False)
    doctor_id = db.Column(db.String(32), db.ForeignKey('doctors.doctor_id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    time = db.Column(db.String(5), nullable=False)          # "HH:MM"
    mode = db.Column(db.String(10), nullable=False, default='offline')   # online | offline
    reason = db.Column(db.Text, nullable=False, default='')
    # pending | confirmed | rescheduled | completed | rejected | cancelled
    status = db.Column(db.String(15), nullable=False, default='pending')
    # Set to 1 while the appointment holds its time slot, NULL otherwise.
    # MySQL allows many NULLs in a unique index, so the unique constraint below
    # blocks double-booking but still allows many cancelled/rejected rows.
    active_slot = db.Column(db.SmallInteger, nullable=True, default=1)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    patient = db.relationship('Patient', lazy='joined')
    doctor = db.relationship('Doctor', lazy='joined')

    __table_args__ = (
        UniqueConstraint('doctor_id', 'date', 'time', 'active_slot', name='uq_doctor_active_slot'),
        Index('ix_appointments_patient_date', 'patient_id', 'date'),
        Index('ix_appointments_doctor_date', 'doctor_id', 'date'),
    )

    def set_status(self, status):
        """Always change status through this method so active_slot stays correct."""
        self.status = status
        self.active_slot = 1 if status in ACTIVE_APPOINTMENT_STATUSES else None

    def to_dict(self):
        return {
            'appointment_id': self.appointment_id,
            'patient_id': self.patient_id,
            'doctor_id': self.doctor_id,
            'date': iso(self.date),
            'time': self.time,
            'mode': self.mode,
            'reason': self.reason,
            'status': self.status,
            'created_at': iso(self.created_at),
        }


# ─────────────────────────────────────────────
# MEDICAL RECORDS
# ─────────────────────────────────────────────
class MedicalRecord(db.Model):
    __tablename__ = 'medical_records'

    id = db.Column(db.Integer, primary_key=True)
    record_id = db.Column(db.String(32), unique=True, nullable=False)
    patient_id = db.Column(db.String(32), db.ForeignKey('patients.patient_id'), nullable=False)
    doctor_id = db.Column(db.String(32), db.ForeignKey('doctors.doctor_id'), nullable=False)
    symptoms = db.Column(db.JSON, nullable=False, default=list)
    disease = db.Column(db.String(150), nullable=False, default='')
    # {"medicines": [...], "instructions": "..."}
    prescription = db.Column(db.JSON, nullable=False, default=dict)
    consultation_mode = db.Column(db.String(10), nullable=False, default='offline')
    consultation_notes = db.Column(db.Text, nullable=False, default='')
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    doctor = db.relationship('Doctor', lazy='joined')

    __table_args__ = (
        Index('ix_records_patient_created', 'patient_id', 'created_at'),
    )

    def to_dict(self):
        return {
            'record_id': self.record_id,
            'patient_id': self.patient_id,
            'doctor_id': self.doctor_id,
            'doctor_name': self.doctor.name if self.doctor else '',
            'date': iso(self.created_at),
            'symptoms': self.symptoms or [],
            'disease': self.disease,
            'prescription': self.prescription or {},
            'consultation_mode': self.consultation_mode,
            'consultation_notes': self.consultation_notes,
            'created_at': iso(self.created_at),
        }


# ─────────────────────────────────────────────
# PRESCRIPTIONS
# ─────────────────────────────────────────────
class Prescription(db.Model):
    __tablename__ = 'prescriptions'

    id = db.Column(db.Integer, primary_key=True)
    prescription_id = db.Column(db.String(32), unique=True, nullable=False)
    record_id = db.Column(db.String(32), db.ForeignKey('medical_records.record_id'), nullable=True)
    patient_id = db.Column(db.String(32), db.ForeignKey('patients.patient_id'), nullable=False)
    doctor_id = db.Column(db.String(32), db.ForeignKey('doctors.doctor_id'), nullable=False)
    disease = db.Column(db.String(150), nullable=False, default='')
    # [{"name": "", "dosage": "", "duration": "", "instructions": ""}]
    medicines = db.Column(db.JSON, nullable=False, default=list)
    general_instructions = db.Column(db.Text, nullable=False, default='')
    status = db.Column(db.String(10), nullable=False, default='active')
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    patient = db.relationship('Patient', lazy='joined')
    doctor = db.relationship('Doctor', lazy='joined')
    record = db.relationship('MedicalRecord', lazy='joined')

    __table_args__ = (
        Index('ix_prescriptions_patient_created', 'patient_id', 'created_at'),
        Index('ix_prescriptions_doctor_created', 'doctor_id', 'created_at'),
    )

    def to_dict(self):
        return {
            'prescription_id': self.prescription_id,
            'record_id': self.record_id,
            'patient_id': self.patient_id,
            'doctor_id': self.doctor_id,
            'doctor_name': self.doctor.name if self.doctor else '',
            'patient_name': self.patient.name if self.patient else '',
            'disease': self.disease,
            'symptoms': (self.record.symptoms if self.record else []) or [],
            'medicines': self.medicines or [],
            'general_instructions': self.general_instructions,
            'date': iso(self.created_at),
            'status': self.status,
        }


# ─────────────────────────────────────────────
# OTP (registration verification)
# ─────────────────────────────────────────────
class OTP(db.Model):
    __tablename__ = 'otps'

    id = db.Column(db.Integer, primary_key=True)
    phone = db.Column(db.String(15), nullable=False, index=True)
    otp_hash = db.Column(db.String(64), nullable=False)      # the OTP itself is never stored
    temp_data = db.Column(db.JSON, nullable=False)            # registration data waiting for verification
    attempts = db.Column(db.Integer, nullable=False, default=0)
    verified = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


# ─────────────────────────────────────────────
# RATINGS
# ─────────────────────────────────────────────
class Rating(db.Model):
    __tablename__ = 'ratings'

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.String(32), db.ForeignKey('patients.patient_id'), nullable=False)
    doctor_id = db.Column(db.String(32), db.ForeignKey('doctors.doctor_id'), nullable=False, index=True)
    # unique: one rating per appointment
    appointment_id = db.Column(db.String(32), db.ForeignKey('appointments.appointment_id'),
                               unique=True, nullable=False)
    score = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.Text, nullable=False, default='')
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        CheckConstraint('score >= 1 AND score <= 5', name='ck_ratings_score'),
    )


# ─────────────────────────────────────────────
# NOTIFICATIONS
# ─────────────────────────────────────────────
class Notification(db.Model):
    __tablename__ = 'notifications'

    id = db.Column(db.Integer, primary_key=True)
    recipient_id = db.Column(db.String(32), nullable=False)    # patient_id or doctor_id
    recipient_type = db.Column(db.String(10), nullable=False)  # patient | doctor
    type = db.Column(db.String(30), nullable=False)
    message = db.Column(db.Text, nullable=False)
    prescription_id = db.Column(db.String(32), nullable=True)
    read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    __table_args__ = (
        Index('ix_notifications_recipient_created', 'recipient_id', 'created_at'),
    )

    def to_dict(self):
        return {
            'type': self.type,
            'message': self.message,
            'prescription_id': self.prescription_id,
            'read': self.read,
            'created_at': iso(self.created_at),
        }
