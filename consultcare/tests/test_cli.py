from backend.models.models import Doctor, Patient


def test_seed_demo_requires_password_and_is_repeatable(app, monkeypatch):
    runner = app.test_cli_runner()

    monkeypatch.setenv('SEED_DEFAULT_PASSWORD', '')
    monkeypatch.setenv('SEED_DOCTOR_PASSWORD', 'DOCPASS01')
    res = runner.invoke(args=['seed-demo'])
    assert res.exit_code != 0 and 'SEED_DEFAULT_PASSWORD' in res.output

    monkeypatch.setenv('SEED_DEFAULT_PASSWORD', 'Demo12345')
    monkeypatch.setenv('SEED_DOCTOR_PASSWORD', 'DOCPASS01')
    assert runner.invoke(args=['seed-demo']).exit_code == 0
    again = runner.invoke(args=['seed-demo'])
    assert again.exit_code == 0 and 'already seeded' in again.output
    with app.app_context():
        doctor = Doctor.query.one()
        assert doctor.doctor_id == 'DOC01'
        assert doctor.check_password('DOCPASS01')
        assert Patient.query.count() == 1


def test_seed_refuses_production(app, monkeypatch):
    monkeypatch.setitem(app.config, 'IS_PRODUCTION', True)
    monkeypatch.setenv('SEED_DEFAULT_PASSWORD', 'Demo12345')
    monkeypatch.setenv('SEED_DOCTOR_PASSWORD', 'DOCPASS01')
    assert app.test_cli_runner().invoke(args=['seed-demo']).exit_code != 0
