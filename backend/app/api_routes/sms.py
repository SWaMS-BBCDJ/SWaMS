
from datetime import datetime
import re

from flask import current_app, jsonify, request

from app import db
from app.models import SMSCommand, AlertIncident
from app.api_routes import main
from app.api_routes.helpers import get_operator_account


# ==========================================
# QUEUE SENSOR ALERT SMS
# ==========================================

@main.post("/api/device/sms-alerts")
def queue_sensor_alert_sms():

    key = request.headers.get("X-Device-Key")

    if key != current_app.config["DEVICE_API_KEY"]:
        return jsonify(error="unauthorized"), 401

    data = request.get_json(silent=True) or {}

    message = str(data.get("message", "")).strip()

    if not message:
        return jsonify(error="message is required"), 400

    if len(message) > 1000:
        return jsonify(error="message is too long"), 400

    operator, error = get_operator_account()

    if error:
        return error

    if not operator.mobile_number:
        return jsonify(error="operator mobile number is missing"), 409

    command = SMSCommand(
        incident_id=None,
        phone_number=operator.mobile_number,
        message=message,
        status="PENDING",
    )

    try:
        db.session.add(command)
        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception("Failed to queue sensor alert SMS")
        return jsonify(error="failed to queue SMS"), 500

    return jsonify(
        message="Sensor alert SMS queued successfully",
        command_id=command.id,
        status=command.status,
    ), 201


# ==========================================
# GET NEXT SMS COMMAND
# ESP32
# ==========================================

@main.post("/api/device/sms-commands/next")
def get_next_sms_command():

    key = request.headers.get("X-Device-Key")

    if key != current_app.config["DEVICE_API_KEY"]:
        return jsonify(error="unauthorized"), 401

    command = SMSCommand.query.filter_by(
        status="PENDING"
    ).order_by(
        SMSCommand.created_at.asc(),
        SMSCommand.id.asc(),
    ).first()

    if command is None:
        return jsonify(command=None), 200

    command.status = "SENDING"
    command.claimed_at = datetime.utcnow()
    command.attempt_started_at = None

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Failed to claim SMS command"
        )
        return jsonify(error="failed to claim SMS command"), 500

    return jsonify(
        command={
            "id": command.id,
            "phone_number": command.phone_number,
            "message": command.message,
        }
    ), 200


# ==========================================
# START SMS TRANSMISSION
# ESP32
# ==========================================

@main.post("/api/device/sms-commands/<int:command_id>/start")
def start_sms_command(command_id):

    key = request.headers.get("X-Device-Key")

    if key != current_app.config["DEVICE_API_KEY"]:
        return jsonify(error="unauthorized"), 401

    command = db.session.get(SMSCommand, command_id)

    if command is None:
        return jsonify(error="command not found"), 404

    if command.status != "SENDING":
        return jsonify(
            error="command is not in SENDING status"
        ), 409

    # Allow repeated requests without changing the original timestamp.
    if command.attempt_started_at is not None:
        return jsonify(
            message="SMS transmission already started",
            command_id=command.id,
            status=command.status,
            attempt_started_at=command.attempt_started_at.isoformat(),
        ), 200

    command.attempt_started_at = datetime.utcnow()

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Failed to record SMS transmission start"
        )
        return jsonify(error="failed to record transmission start"), 500

    return jsonify(
        message="SMS transmission start recorded",
        command_id=command.id,
        status=command.status,
        attempt_started_at=command.attempt_started_at.isoformat(),
    ), 200


# ==========================================
# UPDATE SMS COMMAND RESULT
# ESP32
# ==========================================

@main.post("/api/device/sms-commands/<int:command_id>/result")
def update_sms_command_result(command_id):

    key = request.headers.get("X-Device-Key")

    if key != current_app.config["DEVICE_API_KEY"]:
        return jsonify(error="unauthorized"), 401

    command = db.session.get(SMSCommand, command_id)

    if command is None:
        return jsonify(error="command not found"), 404

    data = request.get_json(silent=True) or {}
    result = str(data.get("status", "")).strip().upper()

    if result not in ("SENT", "FAILED"):
        return jsonify(error="status must be SENT or FAILED"), 400

    # Accept repeated reports with the same result.
    if command.status == result:
        return jsonify(
            message="SMS command result already recorded",
            command_id=command.id,
            status=command.status,
        ), 200

    # Only accept results for commands currently being sent.
    if command.status != "SENDING":
        return jsonify(
            error="conflicting or invalid command result"
        ), 409

    now = datetime.utcnow()
    command.status = result

    if result == "SENT":
        command.sent_at = now
        command.failed_at = None

    elif result == "FAILED":
        command.failed_at = now

        # Only incident-related critical alerts and reminders
        # receive an immediate retry.
        is_critical_incident_sms = (
            command.incident_id is not None
            and (
                command.message.startswith("SWaMS CRITICAL ALERT:")
                or command.message.startswith("SWaMS CRITICAL REMINDER:")
            )
        )

        # Do not immediately retry an immediate retry.
        if (
            is_critical_incident_sms
            and not command.is_immediate_retry
        ):
            retry_command = SMSCommand(
                incident_id=command.incident_id,
                command_type=command.command_type,
                phone_number=command.phone_number,
                message=command.message,
                status="PENDING",
                is_immediate_retry=True,
            )

            db.session.add(retry_command)

            print(
                f"IMMEDIATE SMS RETRY QUEUED: "
                f"INC-{command.incident_id:03d}"
            )

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Failed to save SMS command result"
        )
        return jsonify(error="failed to save SMS result"), 500

    return jsonify(
        message="SMS command result saved",
        command_id=command.id,
        status=command.status,
    ), 200


# ==========================================
# RECEIVE INCOMING SMS ACKNOWLEDGMENT
# ==========================================

@main.post("/api/device/sms/receive")
def receive_incoming_sms():

    key = request.headers.get("X-Device-Key")

    if key != current_app.config["DEVICE_API_KEY"]:
        return jsonify(error="unauthorized"), 401

    data = request.get_json(silent=True) or {}

    sender = str(data.get("sender", "")).strip()
    message = str(data.get("message", "")).strip().upper()

    if not sender or not message:
        return jsonify(error="sender and message are required"), 400

    # Accept ACK followed by a specific incident number.
    match = re.fullmatch(r"ACK\s+INC-(\d+)", message)

    if not match:
        return jsonify(
            error="invalid command. Use ACK INC-001."
        ), 400

    incident_id = int(match.group(1))

    operator, error = get_operator_account()

    if error:
        return error

    if not operator.mobile_number:
        return jsonify(error="operator number not configured"), 409

    # Normalize phone numbers before comparing.
    sender_number = re.sub(r"\D", "", sender)
    operator_number = re.sub(r"\D", "", operator.mobile_number)

    if sender_number.startswith("0"):
        sender_number = "63" + sender_number[1:]

    if operator_number.startswith("0"):
        operator_number = "63" + operator_number[1:]

    if sender_number != operator_number:
        return jsonify(error="unauthorized sender"), 403

    # Find the exact incident specified in the SMS.
    incident = db.session.get(AlertIncident, incident_id)

    if incident is None:
        return jsonify(error="incident not found"), 404

    if incident.status != "ACTIVE":
        return jsonify(error="incident is no longer active"), 409

    # Do not reset the one-hour cooldown for duplicate ACK messages.
    if incident.acknowledged_at is not None:
        return jsonify(
            message="incident already acknowledged",
            incident_id=incident.id,
            acknowledged_at=incident.acknowledged_at.isoformat(),
        ), 200

    incident.acknowledged_at = datetime.utcnow()

    db.session.commit()

    return jsonify(
        message="incident acknowledged successfully",
        incident_id=incident.id,
        acknowledged_at=incident.acknowledged_at.isoformat(),
    ), 200
