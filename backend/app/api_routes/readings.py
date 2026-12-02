from app.api_routes.helpers import token_required
import math

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import current_app, jsonify, request

from app import db
from app.models import (
    User,
    AlertIncident,
    ErrorLog,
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
        ph_status=reading.ph_status,
        temperature=reading.temperature,
        temperature_status=reading.temperature_status,
        turbidity=reading.turbidity,
        turbidity_status=reading.turbidity_status,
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
    # 1. VALIDATE EACH SENSOR INDEPENDENTLY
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
    sensor_statuses = {}
    invalid_sensors = []

    for parameter, rules in sensor_rules.items():

        raw_value = data.get(parameter)

        # Missing or null reading
        if raw_value is None:
            sensor_statuses[parameter] = "ERROR"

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

        # Convert to number
        try:
            value = float(raw_value)

        except (TypeError, ValueError):
            sensor_statuses[parameter] = "ERROR"

            invalid_sensors.append({
                "parameter": parameter,
                "value": None,
                "event_type": "INVALID_READING",
                "message": (
                    f"INVALID READING: {parameter} "
                    "sensor returned a non-numeric value."
                ),
            })
            continue

        # Reject NaN and infinity
        if not math.isfinite(value):
            sensor_statuses[parameter] = "ERROR"

            invalid_sensors.append({
                "parameter": parameter,
                "value": None,
                "event_type": "INVALID_READING",
                "message": (
                    f"INVALID READING: {parameter} "
                    "sensor returned a non-finite value."
                ),
            })
            continue

        # DS18B20 disconnected/error sentinel
        if parameter == "temperature" and value == -127:
            sensor_statuses[parameter] = "ERROR"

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
            sensor_statuses[parameter] = "ERROR"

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

        # Valid reading
        sensor_values[parameter] = value
        sensor_statuses[parameter] = "OK"

    all_sensors_valid = len(sensor_values) == 3

    # ==========================================
    # 2. CHECK POND CONFIGURATION
    # ==========================================

    pond = Pond.query.first()

    if pond is None:
        return jsonify(error="no pond configured"), 409

    # ==========================================
    # 3. RECORD SENSOR ERRORS AND RECOVERIES
    # ==========================================

    try:

        error_types = (
            "SENSOR_FAILURE",
            "INVALID_READING",
        )

        for event in invalid_sensors:

            parameter = event["parameter"]

            latest_event = ErrorLog.query.filter_by(
                parameter=parameter
            ).order_by(
                ErrorLog.detected_at.desc(),
                ErrorLog.id.desc(),
            ).first()

            # Avoid creating a new error log every upload
            # while the same sensor remains faulty.
            if (
                latest_event is None
                or latest_event.event_type not in error_types
            ):
                log_sensor_event(
                    db,
                    parameter,
                    event["value"],
                    event["event_type"],
                    event["message"],
                )

        # Record recovery only when the sensor has a
        # valid reading after a previously logged error.
        for parameter in sensor_values:

            latest_event = ErrorLog.query.filter_by(
                parameter=parameter
            ).order_by(
                ErrorLog.detected_at.desc(),
                ErrorLog.id.desc(),
            ).first()

            if (
                latest_event is not None
                and latest_event.event_type in error_types
            ):
                log_sensor_event(
                    db,
                    parameter,
                    sensor_values[parameter],
                    "SENSOR_RECOVERED",
                    (
                        f"SENSOR RECOVERED: {parameter} "
                        "sensor is providing valid readings again."
                    ),
                )

        # ==========================================
        # 4. UPDATE LIVE READING
        # ==========================================

        measurement_time = datetime.now(
            timezone.utc
        ).replace(tzinfo=None)

        live_reading = LiveReading.query.filter_by(
            pond_id=pond.id
        ).first()

        if live_reading is None:

            live_reading = LiveReading(
                pond_id=pond.id,
                timestamp=measurement_time,

                # No previous value exists for a failed sensor.
                ph=sensor_values.get("ph"),
                temperature=sensor_values.get("temperature"),
                turbidity=sensor_values.get("turbidity"),

                ph_status=sensor_statuses["ph"],
                temperature_status=sensor_statuses["temperature"],
                turbidity_status=sensor_statuses["turbidity"],
            )

            db.session.add(live_reading)

        else:

            live_reading.timestamp = measurement_time

            # Update only valid values.
            # Preserve the last valid numeric value for failed sensors.
            if "ph" in sensor_values:
                live_reading.ph = sensor_values["ph"]

            if "temperature" in sensor_values:
                live_reading.temperature = sensor_values["temperature"]

            if "turbidity" in sensor_values:
                live_reading.turbidity = sensor_values["turbidity"]

            # Always update the individual sensor statuses.
            live_reading.ph_status = sensor_statuses["ph"]
            live_reading.temperature_status = sensor_statuses["temperature"]
            live_reading.turbidity_status = sensor_statuses["turbidity"]

        # ==========================================
        # 5. SAVE COMPLETE SENSOR READINGS ONLY
        # ==========================================

        if all_sensors_valid:

            ph = sensor_values["ph"]
            temperature = sensor_values["temperature"]
            turbidity = sensor_values["turbidity"]

            sensor_reading = SensorReading(
                pond_id=pond.id,
                timestamp=measurement_time,
                ph=ph,
                temperature=temperature,
                turbidity=turbidity,
            )

            db.session.add(sensor_reading)

            # ==========================================
            # 6. UPDATE CURRENT HOURLY BUFFER
            # ==========================================

            measurement_time_ph = measurement_time.replace(
                tzinfo=timezone.utc
            ).astimezone(ZoneInfo("Asia/Manila"))

            hour_start_ph = measurement_time_ph.replace(
                minute=0,
                second=0,
                microsecond=0,
            )

            hour_start_utc = (
                hour_start_ph
                .astimezone(timezone.utc)
                .replace(tzinfo=None)
            )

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

                    # Keep the latest complete valid reading
                    # received during this hour.
                    buffer.ph = ph
                    buffer.temperature = temperature
                    buffer.turbidity = turbidity

            else:
                print(
                    "HOURLY BUFFER NOT RECREATED: "
                    f"Hour already finalized for {hour_start_utc}"
                )

        else:

            print(
                "PARTIAL SENSOR UPLOAD: "
                f"Valid sensors: {list(sensor_values.keys())}; "
                f"Invalid sensors: "
                f"{[event['parameter'] for event in invalid_sensors]}"
            )

        # ==========================================
        # 7. EVALUATE VALID SENSOR VALUES
        # ==========================================

        breaches = evaluate(sensor_values)

        print("DEBUG VALID SENSOR VALUES:", sensor_values)
        print("DEBUG SENSOR STATUSES:", sensor_statuses)
        print("DEBUG UPLOAD BREACHES:", breaches)
        print("DEBUG UPLOAD LIMITS:", get_limits())

        # This temporary Reading is used only for alert logging.
        # It is not inserted into historical readings.
        alert_reading = Reading(
            pond_id=pond.id,
            timestamp=measurement_time,
            ph=sensor_values.get("ph"),
            temperature=sensor_values.get("temperature"),
            turbidity=sensor_values.get("turbidity"),
            is_anomalous=bool(breaches),
        )

        log_alerts(
            alert_reading,
            breaches,
            db,
            sensor_values,
        )

        active_incident = AlertIncident.query.filter_by(
            pond_id=pond.id,
            status="ACTIVE",
        ).order_by(
            AlertIncident.detected_at.desc()
        ).first()

        if active_incident:
            queue_initial_critical_sms(
                active_incident,
                breaches,
            )

        # ==========================================
        # 8. COMMIT DATABASE CHANGES
        # ==========================================

        db.session.commit()

        return jsonify(
            id=live_reading.id,
            partial=not all_sensors_valid,
            sensor_statuses=sensor_statuses,
            invalid_sensors=invalid_sensors,
            is_anomalous=bool(breaches),
            breaches=breaches,
            alerts=[
                breach["parameter"]
                for breach in breaches
            ],
        ), 201

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Failed to process sensor upload"
        )

        return jsonify(
            error="Failed to process sensor upload"
        ), 500