# Appointments, doctor workflow, prescriptions, ratings, and "who can see what".
from datetime import date, timedelta

import pytest
from sqlalchemy.exc import IntegrityError

from backend.extensions import db
from backend.models.models import Appointment, Doctor
from tests.conftest import appointment_status, book, future_date


def rx_payload(patient_id='PAT-A', appointment_id='', **extra):
    body = {'patient_id': patient_id, 'disease': 'Influenza', 'symptoms': ['fever', 'cough'],
            'medicines': [{'name': 'Paracetamol 650mg', 'dosage': '1 tab', 'duration': '5 days',
                           'instructions': 'Every 6 hrs'}],
            'general_instructions': 'Rest', 'consultation_mode': 'offline',
            'appointment_id': appointment_id}
    body.update(extra)
    return body


# ── Booking ────────────────────────────────────────────
def test_booking_and_slots(patient_a, doctors):
    res = book(patient_a)
    assert res.status_code == 200
    slots = patient_a.get('/api/appointments/slots', query_string={
        'doctor_id': 'DOC-1', 'date': future_date()}).get_json()
    assert '10:00' not in slots['available_slots'] and '10:00' in slots['booked_slots']


def test_booking_validation(patient_a, doctors):
    past = (date.today() - timedelta(days=1)).isoformat()
    assert book(patient_a, day=past).status_code == 400
    assert book(patient_a, time='03:00').status_code == 400          # outside doctor's hours
    assert book(patient_a, time='25:99').status_code == 400
    assert book(patient_a, mode='telepathy').status_code == 400
    assert book(patient_a, doctor_id='NOPE').status_code == 404
    assert book(patient_a, day='31-12-2030').status_code == 400


def test_double_booking_is_blocked(patient_a, patient_b, doctors):
    assert book(patient_a).status_code == 200
    second = book(patient_b)
    assert second.status_code == 400 and 'already booked' in second.get_json()['message']


def test_database_itself_blocks_double_booking(app, patients, doctors):
    with app.app_context():
        for apt_id in ('A1', 'A2'):
            a = Appointment(appointment_id=apt_id, patient_id='PAT-A', doctor_id='DOC-1',
                            date=date.today() + timedelta(days=5), time='09:00')
            a.set_status('pending')
            db.session.add(a)
        with pytest.raises(IntegrityError):
            db.session.commit()
        db.session.rollback()


def test_cancel_frees_slot(patient_a, patient_b, doctors):
    apt_id = book(patient_a).get_json()['appointment_id']
    assert patient_b.put(f'/api/appointments/{apt_id}/cancel').status_code == 404   # not theirs
    assert patient_a.put(f'/api/appointments/{apt_id}/cancel').status_code == 200
    assert book(patient_b).status_code == 200                                      # slot is free again


# ── Who can see what ───────────────────────────────────
def test_not_logged_in_gets_401(client):
    for url in ('/api/patients/profile', '/api/patients/records', '/api/doctors/profile',
                '/api/doctors/patient/PAT-A', '/api/patients/PAT-A'):
        assert client.get(url).status_code == 401


def test_roles_are_separated(patient_a, doctor_1):
    assert patient_a.get('/api/doctors/appointments').status_code == 401
    assert doctor_1.get('/api/patients/records').status_code == 401
    assert patient_a.post('/api/appointments/book', json={}).status_code == 400


def test_patient_cannot_read_other_patient(patient_a, patients):
    assert patient_a.get('/api/patients/PAT-A').status_code == 200
    assert patient_a.get('/api/patients/PAT-B').status_code == 403


def test_doctor_needs_an_appointment_to_open_a_patient(patient_a, doctor_1, doctor_2, doctors):
    assert doctor_1.get('/api/doctors/patient/PAT-A').status_code == 403
    book(patient_a, doctor_id='DOC-1')
    assert doctor_1.get('/api/doctors/patient/PAT-A').status_code == 200
    assert doctor_2.get('/api/doctors/patient/PAT-A').status_code == 403      # other doctor: still blocked
    assert doctor_2.get('/api/patients/PAT-A').status_code == 403
    assert doctor_2.post('/api/doctors/ai/analyze', json={
        'patient_id': 'PAT-A', 'manual_symptoms': ['fever']}).status_code == 403
    assert doctor_2.post('/api/doctors/prescription/draft', json={
        'patient_id': 'PAT-A', 'disease': 'Influenza', 'symptoms': ['fever']}).status_code == 403
    assert doctor_2.post('/api/doctors/prescription/save', json=rx_payload()).status_code == 403


def test_prescription_downloads_are_private(app, patient_a, patient_b, doctor_1, doctor_2):
    apt_id = book(patient_a).get_json()['appointment_id']
    doctor_1.put(f'/api/doctors/appointments/{apt_id}', json={'status': 'confirmed'})
    rx_id = doctor_1.post('/api/doctors/prescription/save',
                          json=rx_payload(appointment_id=apt_id)).get_json()['prescription_id']
    url_p, url_d = (f'/api/patients/prescriptions/{rx_id}/download',
                    f'/api/doctors/prescription/{rx_id}/download')
    ok = patient_a.get(url_p)
    assert ok.status_code == 200 and ok.mimetype == 'application/pdf' and ok.data.startswith(b'%PDF')
    assert patient_b.get(url_p).status_code == 403
    assert doctor_2.get(url_d).status_code == 403
    assert doctor_2.get(url_p).status_code == 403
    assert doctor_1.get(url_d).status_code == 200


# ── Doctor workflow ────────────────────────────────────
def test_status_changes_follow_rules(app, patient_a, doctor_1, doctor_2):
    apt_id = book(patient_a).get_json()['appointment_id']
    put = lambda c, body: c.put(f'/api/doctors/appointments/{apt_id}', json=body)
    assert put(doctor_2, {'status': 'confirmed'}).status_code == 404          # not their appointment
    assert put(doctor_1, {'status': 'completed'}).status_code == 400          # pending -> completed not allowed
    assert put(doctor_1, {'status': 'banana'}).status_code == 400
    assert put(doctor_1, {'status': 'confirmed'}).status_code == 200
    assert appointment_status(app, apt_id) == 'confirmed'
    notes = patient_a.get('/api/patients/notifications').get_json()['notifications']
    assert any('confirmed' in n['message'] for n in notes)


def test_reschedule_rules(app, patient_a, patient_b, doctor_1):
    first = book(patient_a, time='10:00').get_json()['appointment_id']
    book(patient_b, time='11:00')
    url = f'/api/doctors/appointments/{first}'
    assert doctor_1.put(url, json={'status': 'rescheduled'}).status_code == 400            # no new time
    assert doctor_1.put(url, json={'status': 'rescheduled', 'new_date': future_date(),
                                   'new_time': '11:00'}).status_code == 400                 # slot taken
    assert doctor_1.put(url, json={'status': 'rescheduled', 'new_date': future_date(),
                                   'new_time': '14:00'}).status_code == 200
    slots = patient_a.get('/api/appointments/slots', query_string={
        'doctor_id': 'DOC-1', 'date': future_date()}).get_json()
    assert '14:00' in slots['booked_slots'] and '10:00' in slots['available_slots']


def test_search_is_safe_and_hides_secrets(client, doctors):
    res = client.get('/api/doctors/search', query_string={'specialization': 'general'}).get_json()
    assert len(res['doctors']) == 2
    assert all('password' not in d and 'password_hash' not in d for d in res['doctors'])
    assert client.get('/api/doctors/search', query_string={'specialization': '%'}).get_json()['doctors'] == []
    assert client.get('/api/doctors/search', query_string={'location': "x' OR '1'='1"}).get_json()['doctors'] == []


def test_availability_validation(doctor_1, app):
    ok = doctor_1.put('/api/doctors/availability', json={'availability': {'monday': ['09:00', '10:30']}})
    assert ok.status_code == 200
    assert doctor_1.put('/api/doctors/availability', json={'availability': {'funday': ['09:00']}}).status_code == 400
    assert doctor_1.put('/api/doctors/availability', json={'availability': {'monday': ['9am']}}).status_code == 400
    assert doctor_1.put('/api/doctors/availability', json={}).status_code == 400
    with app.app_context():
        assert Doctor.query.filter_by(doctor_id='DOC-1').one().availability == {'monday': ['09:00', '10:30']}


def test_consultation_to_prescription_to_rating(app, patient_a, doctor_1):
    apt_id = book(patient_a).get_json()['appointment_id']
    doctor_1.put(f'/api/doctors/appointments/{apt_id}', json={'status': 'confirmed'})

    assert patient_a.post('/api/patients/rate-doctor', json={            # not completed yet
        'appointment_id': apt_id, 'score': 5}).status_code == 400

    bad = rx_payload(appointment_id=apt_id, medicines=[{'dosage': '1'}])
    assert doctor_1.post('/api/doctors/prescription/save', json=bad).status_code == 400
    assert doctor_1.post('/api/doctors/prescription/save', json=rx_payload(
        appointment_id='APT-NOTMINE')).status_code == 404

    saved = doctor_1.post('/api/doctors/prescription/save', json=rx_payload(appointment_id=apt_id))
    assert saved.status_code == 200, saved.get_json()
    assert appointment_status(app, apt_id) == 'completed'

    records = patient_a.get('/api/patients/records').get_json()['records']
    assert records[0]['disease'] == 'Influenza' and records[0]['doctor_name'] == 'Arjun'
    rx = patient_a.get('/api/patients/prescriptions').get_json()['prescriptions'][0]
    assert rx['medicines'][0]['name'] == 'Paracetamol 650mg' and rx['patient_name'] == 'Test Patient'
    assert any(n['type'] == 'prescription_ready' for n in
               patient_a.get('/api/patients/notifications').get_json()['notifications'])
    assert doctor_1.get('/api/doctors/prescriptions').get_json()['prescriptions'][0]['prescription_id'] == rx['prescription_id']

    # Ratings
    assert patient_a.post('/api/patients/rate-doctor', json={'appointment_id': apt_id, 'score': 9}).status_code == 400
    assert patient_a.post('/api/patients/rate-doctor', json={'appointment_id': apt_id, 'score': 4}).status_code == 200
    again = patient_a.post('/api/patients/rate-doctor', json={'appointment_id': apt_id, 'score': 5})
    assert again.status_code == 400 and 'Already' in again.get_json()['message']
    profile = doctor_1.get('/api/doctors/profile').get_json()['doctor']
    assert profile['rating'] == 4.0 and profile['rating_count'] == 1


def test_other_patient_cannot_rate_my_appointment(patient_a, patient_b, doctor_1):
    apt_id = book(patient_a).get_json()['appointment_id']
    doctor_1.put(f'/api/doctors/appointments/{apt_id}', json={'status': 'confirmed'})
    doctor_1.post('/api/doctors/prescription/save', json=rx_payload(appointment_id=apt_id))
    assert patient_b.post('/api/patients/rate-doctor', json={'appointment_id': apt_id, 'score': 1}).status_code == 404


def test_doctor_notifications(patient_a, doctor_1):
    book(patient_a)
    notes = doctor_1.get('/api/doctors/notifications').get_json()['notifications']
    assert len(notes) == 1 and notes[0]['type'] == 'new_appointment'
    assert patient_a.get('/api/doctors/notifications').status_code == 401


# ── AI / NLP (the existing models; only the plumbing is tested here) ──
def test_ai_analyze_and_draft(patient_a, doctor_1):
    book(patient_a)
    assert doctor_1.post('/api/doctors/ai/analyze', json={}).status_code == 400
    res = doctor_1.post('/api/doctors/ai/analyze', json={
        'patient_id': 'PAT-A', 'manual_symptoms': ['fever', 'cough', 'body_pain']})
    body = res.get_json()
    assert res.status_code == 200 and body['predictions']
    assert 'not a medical diagnosis' in body['disclaimer']
    assert all(0 <= p['confidence'] <= 100 for p in body['predictions'])

    draft = doctor_1.post('/api/doctors/prescription/draft', json={
        'patient_id': 'PAT-A', 'disease': body['predictions'][0]['disease'], 'symptoms': ['fever']})
    assert draft.status_code == 200 and 'prescription_draft' in draft.get_json()


def test_speech_processing_needs_doctor_and_text(patient_a, doctor_1):
    assert patient_a.post('/api/doctors/speech/process', json={'text': 'fever'}).status_code == 401
    assert doctor_1.post('/api/doctors/speech/process', json={'text': ''}).status_code == 400
    ok = doctor_1.post('/api/doctors/speech/process', json={'text': 'Patient has fever and cough'})
    assert ok.status_code == 200 and 'fever' in ok.get_json()['symptoms']
