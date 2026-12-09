"""Regression tests for the shared ESP32 device-key authentication."""

from datetime import datetime

import dotenv
import pytest
from flask import Flask

# Importing the application package calls load_dotenv(). Keep this test process
# independent from any local or production environment file.
dotenv.load_dotenv = lambda *args, **kwargs: False

from app import db
from app.api_routes import main
from app.api_routes import readings as readings_routes
from app.models import (
    AlertIncident,
    LiveReading,
    Pond,
    SMSCommand,
    SensorReading,
    Threshold,
    User,
)


DEVICE_KEY = "test-only-device-key"

ENDPOINTS = [
    pytest.param(
        "POST",
        "/api/readings",
        {"ph": 7.0, "temperature": 25.0, "turbidity": 1.0},
        id="readings-ingest",
    ),
    pytest.param("GET", "/api/device/thresholds", None, id="device-thresholds"),
    pytest.param(
        "POST",
        "/api/device/sms-alerts",
        {"message": "Test-only alert"},
        id="sms-alerts",
    ),
    pytest.param("POST", "/api/device/sms-commands/next", {}, id="sms-next"),
    pytest.param(
        "POST",
        "/api/device/sms-commands/1/start",
        {},
        id="sms-start",
    ),
    pytest.param(
        "POST",
        "/api/device/sms-commands/1/result",
        {"status": "SENT"},
        id="sms-result",
    ),
    pytest.param(
        "POST",
        "/api/device/sms/receive",
        {"sender": "+639171234567", "message": "ACK INC-001"},
        id="sms-receive",
    ),
]


@pytest.fixture
def app(monkeypatch):
    test_app = Flask(__name__)
    test_app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI="sqlite://",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        DEVICE_API_KEY=DEVICE_KEY,
    )
    db.init_app(test_app)
    test_app.register_blueprint(main)

    with test_app.app_context():
        db.create_all()

    # Keep reading ingestion on the real route and SQLite database, while
    # isolating alert/SMS integrations from these endpoint contract tests.
    monkeypatch.setattr(readings_routes, "evaluate", lambda values: [])
    monkeypatch.setattr(readings_routes, "log_alerts", lambda *args: None)
    monkeypatch.setattr(
        readings_routes, "queue_initial_critical_sms", lambda *args: None
    )

    yield test_app

    with test_app.app_context():
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()


def _seed_valid_endpoint_state(app, path):
    with app.app_context():
        pond = Pond(name="Test pond")
        db.session.add(pond)
        db.session.flush()

        if path == "/api/readings":
            db.session.commit()
            return

        if path == "/api/device/thresholds":
            db.session.add(
                Threshold(
                    parameter="ph",
                    safe_min=6.5,
                    safe_max=8.5,
                    warning_min=6.0,
                    warning_max=9.0,
                )
            )

        elif path == "/api/device/sms-alerts":
            operator = User(
                username="test-operator",
                password_hash="test-only-hash",
                role="operator",
                mobile_number="+639171234567",
            )
            db.session.add(operator)

        elif path == "/api/device/sms-commands/next":
            db.session.add(
                SMSCommand(
                    phone_number="+639171234567",
                    message="Test-only queued message",
                    status="PENDING",
                )
            )

        elif path in (
            "/api/device/sms-commands/1/start",
            "/api/device/sms-commands/1/result",
        ):
            db.session.add(
                SMSCommand(
                    phone_number="+639171234567",
                    message="Test-only queued message",
                    status="SENDING",
                )
            )

        elif path == "/api/device/sms/receive":
            db.session.add(
                User(
                    username="test-operator",
                    password_hash="test-only-hash",
                    role="operator",
                    mobile_number="+639171234567",
                )
            )
            db.session.add(
                AlertIncident(
                    id=1,
                    pond_id=pond.id,
                    detected_at=datetime(2025, 1, 1),
                    last_updated_at=datetime(2025, 1, 1),
                    status="ACTIVE",
                )
            )

        db.session.commit()


def _send(client, method, path, body, key_marker):
    headers = {}
    if key_marker is not None:
        headers["X-Device-Key"] = key_marker
    return client.open(path, method=method, json=body, headers=headers)


@pytest.mark.parametrize("method,path,body", ENDPOINTS)
@pytest.mark.parametrize("key_marker", [None, "", "incorrect-device-key"])
def test_device_endpoints_reject_missing_empty_and_incorrect_keys(
    client, app, method, path, body, key_marker
):
    response = _send(client, method, path, body, key_marker)

    assert response.status_code == 401
    assert response.get_json() == {"error": "unauthorized"}


@pytest.mark.parametrize("method,path,body", ENDPOINTS)
@pytest.mark.parametrize("configured_key", [None, "", 123])
def test_device_endpoints_fail_closed_when_key_is_unconfigured(
    client, app, method, path, body, configured_key
):
    app.config["DEVICE_API_KEY"] = configured_key

    response = _send(client, method, path, body, DEVICE_KEY)

    assert response.status_code == 401
    assert response.get_json() == {"error": "unauthorized"}


@pytest.mark.parametrize("method,path,body", ENDPOINTS)
def test_valid_device_key_preserves_endpoint_behavior(
    client, app, method, path, body
):
    _seed_valid_endpoint_state(app, path)
    response = _send(client, method, path, body, DEVICE_KEY)

    if path == "/api/readings":
        assert response.status_code == 201
        payload = response.get_json()
        assert set(payload) == {
            "id",
            "partial",
            "sensor_statuses",
            "invalid_sensors",
            "is_anomalous",
            "breaches",
            "alerts",
        }
        assert payload["partial"] is False
        assert payload["sensor_statuses"] == {
            "ph": "OK",
            "temperature": "OK",
            "turbidity": "OK",
        }
        with app.app_context():
            assert LiveReading.query.count() == 1
            assert SensorReading.query.count() == 1

    elif path == "/api/device/thresholds":
        assert response.status_code == 200
        assert response.get_json() == {
            "ph": {
                "safe_min": 6.5,
                "safe_max": 8.5,
                "warning_min": 6.0,
                "warning_max": 9.0,
            }
        }

    elif path == "/api/device/sms-alerts":
        assert response.status_code == 201
        payload = response.get_json()
        assert set(payload) == {"message", "command_id", "status"}
        assert payload["status"] == "PENDING"
        with app.app_context():
            assert SMSCommand.query.count() == 1

    elif path == "/api/device/sms-commands/next":
        assert response.status_code == 200
        payload = response.get_json()
        assert set(payload) == {"command"}
        assert set(payload["command"]) == {"id", "phone_number", "message"}
        with app.app_context():
            assert db.session.get(SMSCommand, 1).status == "SENDING"

    elif path == "/api/device/sms-commands/1/start":
        assert response.status_code == 200
        payload = response.get_json()
        assert set(payload) == {
            "message",
            "command_id",
            "status",
            "attempt_started_at",
        }
        assert payload["status"] == "SENDING"
        with app.app_context():
            assert db.session.get(SMSCommand, 1).attempt_started_at is not None

    elif path == "/api/device/sms-commands/1/result":
        assert response.status_code == 200
        assert response.get_json() == {
            "message": "SMS command result saved",
            "command_id": 1,
            "status": "SENT",
        }
        with app.app_context():
            assert db.session.get(SMSCommand, 1).status == "SENT"

    else:
        assert path == "/api/device/sms/receive"
        assert response.status_code == 200
        payload = response.get_json()
        assert set(payload) == {"message", "incident_id", "acknowledged_at"}
        assert payload["message"] == "incident acknowledged successfully"
        with app.app_context():
            assert db.session.get(AlertIncident, 1).acknowledged_at is not None
