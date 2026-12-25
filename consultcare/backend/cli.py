# backend/cli.py
# Command line tools:  flask --app app seed-demo

import os

import click
from sqlalchemy.exc import SQLAlchemyError

from backend.extensions import db
from backend.models.models import (
    Appointment, Doctor, MedicalRecord, Patient, Prescription, utcnow,
)
from backend.services.db_service import (
    generate_appointment_id, generate_prescription_id, generate_record_id,
)
from backend.utils.validation import ApiError, validate_password

DEFAULT_AVAILABILITY = {
    day: ['09:00', '10:00', '11:00', '14:00', '15:00']
    for day in ('monday', 'tuesday', 'wednesday', 'thursday', 'friday')
}

# (doctor_id, name, specialization, gender, phone, location, experience_years)
DEMO_DOCTOR_ID = 'DOC01'
DEMO_DOCTORS = [
    (DEMO_DOCTOR_ID, 'Arjun Sharma', 'General Medicine', 'Male',
     '9876543201', 'Chennai', 8),
]


def register_cli(app):
    @app.cli.command('seed-demo')
    @click.option('--no-sample-history', is_flag=True,
                  help='Do not create the sample appointment, record and prescription.')
    @click.option('--force', is_flag=True, help='Allow seeding when APP_ENV=production.')
    def seed_demo(no_sample_history, force):
        """Create one demo doctor and one demo patient (safe to run many times)."""
        if app.config['IS_PRODUCTION'] and not force:
            raise click.ClickException('Refusing to seed demo data in production (use --force).')

        patient_password = os.getenv('SEED_DEFAULT_PASSWORD', '')
        doctor_password = os.getenv('SEED_DOCTOR_PASSWORD', '')
        try:
            validate_password(patient_password)
        except ApiError as exc:
            raise click.ClickException(
                f'Set SEED_DEFAULT_PASSWORD in your .env file first. {exc.message}.')
        try:
            validate_password(doctor_password)
        except ApiError as exc:
            raise click.ClickException(
                f'Set SEED_DOCTOR_PASSWORD in your .env file first. {exc.message}.')

        try:
            created = []
            for did, name, spec, gender, phone, loc, exp in DEMO_DOCTORS:
                if Doctor.query.filter_by(doctor_id=did).first():
                    continue
                doctor = Doctor(doctor_id=did, name=name, specialization=spec, gender=gender,
                                phone=phone, location=loc, experience=exp,
                                availability=DEFAULT_AVAILABILITY)
                doctor.set_password(doctor_password)
                db.session.add(doctor)
                created.append(did)

            patient = Patient.query.filter_by(patient_id='PAT-TEST-0001').first()
            if not patient:
                patient = Patient(patient_id='PAT-TEST-0001', name='Test Patient', age=25,
                                  dob=utcnow().date().replace(year=utcnow().year - 25),
                                  gender='Male', phone='9999999999', location='Chennai')
                patient.set_password(patient_password)
                db.session.add(patient)
                created.append('PAT-TEST-0001')
                if not no_sample_history:
                    _add_sample_history(patient.patient_id)
            db.session.commit()
        except SQLAlchemyError as exc:
            db.session.rollback()
            raise click.ClickException(f'Database error: {exc.__class__.__name__}: {exc}')

        click.echo(f'Created: {", ".join(created) if created else "nothing new (already seeded)"}')
        click.echo('  Doctor ID  : DOC01 (password from SEED_DOCTOR_PASSWORD)')
        click.echo('  Patient password comes from SEED_DEFAULT_PASSWORD.')
        click.echo('  Patient ID : PAT-TEST-0001')


def _add_sample_history(patient_id):
    """One clearly-labelled demo visit so the patient dashboard is not empty."""
    medicines = [
        {'name': 'Paracetamol 650mg', 'dosage': '1 tab', 'duration': '5 days',
         'instructions': 'Every 6 hrs'},
        {'name': 'ORS Sachets', 'dosage': '1 sachet', 'duration': '3 days',
         'instructions': 'For hydration'},
    ]
    apt = Appointment(appointment_id=generate_appointment_id(), patient_id=patient_id,
                      doctor_id=DEMO_DOCTOR_ID, date=utcnow().date(), time='10:00', mode='offline',
                      reason='Demo data: recurring fever')
    apt.set_status('completed')
    db.session.add(apt)
    record = MedicalRecord(
        record_id=generate_record_id(), patient_id=patient_id, doctor_id=DEMO_DOCTOR_ID,
        symptoms=['fever', 'cough', 'headache', 'fatigue'], disease='Influenza',
        prescription={'medicines': medicines, 'instructions': 'Rest well. Drink warm fluids.'},
        consultation_mode='offline', consultation_notes='Demo data (sample visit)')
    db.session.add(record)
    db.session.add(Prescription(
        prescription_id=generate_prescription_id(), record_id=record.record_id,
        patient_id=patient_id, doctor_id=DEMO_DOCTOR_ID, disease='Influenza',
        medicines=medicines, general_instructions='Rest well. Drink warm fluids.'))
