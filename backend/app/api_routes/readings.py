from app.api_routes.helpers import token_required
import math

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import current_app, jsonify, request

from app import db
from app.models import (
    User,
    AlertIncident,
    HourlyReadingBuffer,
    LiveReading,
    Pond,
    Reading,
    SensorReading,
    SMSCommand,
)

from app.api_routes import main
from app.services.thresholds import (
    evaluate,
    log_alerts,
    get_limits,
    log_sensor_event,
)


def queue_initial_critical_sms(incident, breaches):
    """
    Queue only the initial critical SMS for an incident.

    Recurring reminders are handled by sms_reminders.py.
    """

    critical_breaches = [
        breach for breach in breaches
        if breach.get("severity", "").lower() == "critical"
    ]

    if not critical_breaches:
        return

    breach = critical_breaches[0]

    parameter = breach["parameter"].upper()
    direction = breach["direction"].lower()
    value = breach["value"]

    unit = {
        "ph": "",
        "temperature": " C",
        "turbidity": " NTU",
    }.get(breach["parameter"], "")

    cause = f"{parameter} is {direction} ({value:g}{unit})"

    existing_command = SMSCommand.query.filter(
        SMSCommand.incident_id == incident.id,
        SMSCommand.message.like("SWaMS ALERT:%"),
    ).first()

    if existing_command:
        print(
            f"INITIAL CRITICAL SMS ALREADY EXISTS: "
            f"INC-{incident.id:03d}"
        )
        return

    operator = User.query.filter_by(role="operator").first()

    if not operator or not operator.mobile_number:
        print("SMS NOT QUEUED: Operator mobile number is missing.")
        return

    message = (
        f"SWaMS ALERT: INC-{incident.id:03d}\n"
        f"STATUS: CRITICAL\n"
        f"{cause}\n"
        f"Please check the dashboard. "
        f"Reply ACK INC-{incident.id:03d} to acknowledge."
    )

    command = SMSCommand(
        incident_id=incident.id,
        command_type="ALERT",
        phone_number=operator.mobile_number,
        message=message,
        status="PENDING",
    )

    db.session.add(command)

    print(
        f"INITIAL CRITICAL SMS QUEUED: INC-{incident.id:03d}"
    )


# ==========================================
# HEALTH CHECK
# ==========================================

@main.get("/api/health")
def health():
    return jsonify(status="ok")


# ==========================================
# LATEST SENSOR READING
# ==========================================

@main.get("/api/readings/latest")
@token_required
def latest():

    reading = LiveReading.query.order_by(
        LiveReading.timestamp.desc(),
        LiveReading.id.desc(),
    ).first()

    if reading is None:
        return jsonify(
            readings=[],
            message="no live data yet",
        ), 404

    return jsonify(
        ph=reading.ph,
        temperature=reading.temperature,
        turbidity=reading.turbidity,
        timestamp=reading.timestamp.isoformat() + "Z",
        is_anomalous=False,
    )


# ==========================================
# HISTORICAL SENSOR READINGS
# ==========================================

@main.get("/api/readings/history")
@token_required
def history():

    today = date.today()

    start_datetime = datetime.combine(
        today - timedelta(days=29),
        time.min,
    )

    end_datetime = datetime.combine(
        today + timedelta(days=1),
        time.min,
    )

    rows = Reading.query.filter(
        Reading.timestamp >= start_datetime,
        Reading.timestamp < end_datetime,
    ).order_by(
        Reading.timestamp.desc(),
        Reading.id.desc(),
    ).all()

    rows.reverse()

    return jsonify([
        {
            "t": reading.timestamp.isoformat() + "Z",
            "ph": reading.ph,
            "temperature": reading.temperature,
            "turbidity": reading.turbidity,
        }
        for reading in rows
    ])


# ==========================================
# RECEIVE SENSOR DATA FROM ESP32
# ==========================================

@main.post("/api/readings")
def ingest():

    key = request.headers.get("X-Device-Key")

    if key != current_app.config["DEVICE_API_KEY"]:
        return jsonify(error="unauthorized"), 401

    data = request.get_json(silent=True) or {}

    # ==========================================
    # VALIDATE SENSOR READINGS
    # AND RECORD INVALID SENSOR EVENTS
    # ==========================================

    sensor_rules = {
        "ph": {
            "minimum": 0,
            "maximum": 14,
        },
        "temperature": {
            "minimum": -10,
            "maximum": 60,
        },
        "turbidity": {
            "minimum": 0,
            "maximum": None,
        },
    }

    sensor_values = {}
    invalid_sensors = []

    for parameter, rules in sensor_rules.items():

        raw_value = data.get(parameter)

        # Missing sensor value
        if raw_value is None:
            invalid_sensors.append({
                "parameter": parameter,
                "value": None,
                "event_type": "SENSOR_FAILURE",
                "message": (
                    f"SENSOR FAILURE: {parameter} "
                    "sensor did not provide a reading."
                ),
            })
            continue

        # Convert sensor value to a number
        try:
            value = float(raw_value)

        except (TypeError, ValueError):
            invalid_sensors.append({
                "parameter": parameter,
                "value": raw_value,
                "event_type": "INVALID_READING",
                "message": (
                    f"INVALID READING: {parameter} "
                    "sensor returned a non-numeric value."
                ),
            })
            continue

        # Reject NaN and infinity
        if not math.isfinite(value):
            invalid_sensors.append({
                "parameter": parameter,
                "value": raw_value,
                "event_type": "INVALID_READING",
                "message": (
                    f"INVALID READING: {parameter} "
                    "sensor returned a non-finite value."
                ),
            })
            continue

        # DS18B20 disconnected/error sentinel
        if parameter == "temperature" and value == -127:
            invalid_sensors.append({
                "parameter": parameter,
                "value": value,
                "event_type": "SENSOR_FAILURE",
                "message": (
                    "SENSOR FAILURE: DS18B20 returned "
                    "-127°C error value."
                ),
            })
            continue

        # Check physical sensor range
        minimum = rules["minimum"]
        maximum = rules["maximum"]

        if value < minimum or (
            maximum is not None and value > maximum
        ):
            invalid_sensors.append({
                "parameter": parameter,
                "value": value,
                "event_type": "INVALID_READING",
                "message": (
                    f"INVALID READING: {parameter} "
                    f"value {value} is outside its "
                    "physical range."
                ),
            })
            continue

        sensor_values[parameter] = value

    # Save invalid readings before rejecting the upload
    if invalid_sensors:

        try:
            for event in invalid_sensors:
                log_sensor_event(
                    db,
                    event["parameter"],
                    event["value"],
                    event["event_type"],
                    event["message"],
                )

            db.session.commit()

        except Exception:
            db.session.rollback()

            current_app.logger.exception(
                "Failed to save invalid sensor events"
            )

            return jsonify(
                error="Failed to save sensor error logs"
            ), 500

        return jsonify(
            error="Invalid sensor readings detected",
            invalid_sensors=invalid_sensors,
        ), 400

    # All three sensor readings passed validation
    ph = sensor_values["ph"]
    temperature = sensor_values["temperature"]
    turbidity = sensor_values["turbidity"]

    pond = Pond.query.first()

    if pond is None:
        return jsonify(error="no pond configured"), 409

    # Current measurement timestamp (UTC, stored as naive datetime)
    measurement_time = datetime.now(timezone.utc).replace(tzinfo=None)

    # Convert measurement time to Philippine time
    measurement_time_ph = measurement_time.replace(
        tzinfo=timezone.utc
    ).astimezone(ZoneInfo("Asia/Manila"))

    # Get the beginning of the current Philippine-time hour
    hour_start_ph = measurement_time_ph.replace(
        minute=0,
        second=0,
        microsecond=0,
    )

    # Store the hour start in UTC
    hour_start_utc = (
        hour_start_ph
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )

    # ==========================================
    # 1. SAVE INDIVIDUAL SENSOR READING
    # ==========================================

    sensor_reading = SensorReading(
        pond_id=pond.id,
        timestamp=measurement_time,
        ph=ph,
        temperature=temperature,
        turbidity=turbidity,
    )

    db.session.add(sensor_reading)

    # ==========================================
    # 2. UPDATE LIVE READING
    # ==========================================

    live_reading = LiveReading.query.filter_by(
        pond_id=pond.id
    ).first()

    if live_reading is None:
        live_reading = LiveReading(
            pond_id=pond.id,
            timestamp=measurement_time,
            ph=ph,
            temperature=temperature,
            turbidity=turbidity,
        )
        db.session.add(live_reading)
    else:
        live_reading.timestamp = measurement_time
        live_reading.ph = ph
        live_reading.temperature = temperature
        live_reading.turbidity = turbidity

    # ==========================================
    # 3. UPDATE CURRENT HOURLY BUFFER
    # ==========================================

    finalized_reading = Reading.query.filter_by(
        pond_id=pond.id,
        timestamp=hour_start_utc + timedelta(hours=1),
    ).first()

    if finalized_reading is None:

        buffer = HourlyReadingBuffer.query.filter_by(
            pond_id=pond.id,
            hour_start=hour_start_utc,
        ).first()

        if buffer is None:
            buffer = HourlyReadingBuffer(
                pond_id=pond.id,
                hour_start=hour_start_utc,
                ph=ph,
                temperature=temperature,
                turbidity=turbidity,
            )
            db.session.add(buffer)

        else:
            # Keep the latest valid reading received this hour.
            buffer.ph = ph
            buffer.temperature = temperature
            buffer.turbidity = turbidity

    else:
        print(
            f"HOURLY BUFFER NOT RECREATED: "
            f"Hour already finalized for {hour_start_utc}"
        )

    # ==========================================
    # 4. EVALUATE CURRENT SENSOR VALUES
    # ==========================================

    breaches = evaluate({
        "ph": ph,
        "temperature": temperature,
        "turbidity": turbidity,
    })

    print("DEBUG UPLOAD VALUES:", ph, temperature, turbidity)
    print("DEBUG UPLOAD BREACHES:", breaches)
    print("DEBUG UPLOAD LIMITS:", get_limits())

    # Keep the existing alert logging behavior for now.
    # This temporary Reading object is NOT saved as history.
    alert_reading = Reading(
        pond_id=pond.id,
        timestamp=measurement_time,
        ph=ph,
        temperature=temperature,
        turbidity=turbidity,
        is_anomalous=bool(breaches),
    )

    log_alerts(
        alert_reading,
        breaches,
        db,
        {
            "ph": ph,
            "temperature": temperature,
            "turbidity": turbidity,
        },
    )

    active_incident = AlertIncident.query.filter_by(
        pond_id=pond.id,
        status="ACTIVE",
    ).order_by(
        AlertIncident.detected_at.desc()
    ).first()

    if active_incident:
        queue_initial_critical_sms(active_incident, breaches)

    # ==========================================
    # 5. SAVE DATABASE CHANGES
    # ==========================================

    db.session.commit()

    return jsonify(
        id=live_reading.id,
        is_anomalous=bool(breaches),
        breaches=breaches,
        alerts=[
            breach["parameter"]
            for breach in breaches
        ],
    ), 201
