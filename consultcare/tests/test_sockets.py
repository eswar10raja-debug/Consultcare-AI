# Real-time chat rules: only the patient and doctor of an appointment may join its room.
import pytest

from backend.extensions import socketio
from tests.conftest import book


def _connect(app, http_client):
    return socketio.test_client(app, flask_test_client=http_client)


@pytest.fixture(autouse=True)
def bind_socketio_to_test_app(app):
    # Another test creates a second app, which re-binds the shared socketio object.
    # (The real server creates only one app.) Bind it back once per test.
    socketio.init_app(app, async_mode='threading')


def _last(received, name):
    events = [e for e in received if e['name'] == name]
    return events[-1]['args'][0] if events else None


def test_only_participants_can_chat(app, patient_a, patient_b, doctor_1, doctor_2):
    apt_id = book(patient_a).get_json()['appointment_id']

    pa, d1, pb, d2 = (_connect(app, c) for c in (patient_a, doctor_1, patient_b, doctor_2))

    for outsider in (pb, d2):                       # other patient / other doctor
        outsider.emit('join_consultation', {'appointment_id': apt_id})
        assert _last(outsider.get_received(), 'system_message')['message'] == 'Access denied'

    pa.emit('join_consultation', {'appointment_id': apt_id})
    d1.emit('join_consultation', {'appointment_id': apt_id})
    pa.get_received(); d1.get_received()

    pa.emit('send_message', {'appointment_id': apt_id, 'message': 'Hello doctor', 'sender': 'FAKE NAME'})
    msg = _last(d1.get_received(), 'receive_message')
    assert msg['message'] == 'Hello doctor'
    assert msg['sender'] == 'Test Patient'          # name comes from the login, not from the client
    assert _last(pb.get_received(), 'receive_message') is None
    assert _last(d2.get_received(), 'receive_message') is None


def test_anonymous_cannot_join(app, patient_a, doctors, client):
    apt_id = book(patient_a).get_json()['appointment_id']
    anon = _connect(app, client)
    anon.emit('join_consultation', {'appointment_id': apt_id})
    assert _last(anon.get_received(), 'system_message')['message'] == 'Access denied'
