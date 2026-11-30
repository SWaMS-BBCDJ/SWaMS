
from itsdangerous import URLSafeTimedSerializer, BadSignature
from app.models import User
from functools import wraps
import re
import math

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import (
    Blueprint,
    current_app,
    jsonify,
    request,
)
from sqlalchemy import func
from sqlalchemy.orm import selectinload

from app import db
from app.models import (
    AlertIncident,
    AlertLog,
    HourlyReadingBuffer,
    IncidentParameter,
    LiveReading,
    Pond,
    Reading,
    SensorReading,
    SMSCommand,
    Threshold,
)
from app.services.thresholds import ( 
    evaluate, 
    log_alerts,
    get_limits, 
    log_sensor_event, 
)


main = Blueprint("main", __name__)




def queue_initial_critical_sms(incident, breaches):
    """
    Queue only the initial critical SMS for an incident.

    Recurring reminders are handled by sms_reminders.py.
    """

    # Get all critical breaches.
    critical_breaches = [
        breach for breach in breaches
        if breach.get("severity", "").lower() == "critical"
    ]

    # Only queue an initial SMS when a critical breach exists.
    if not critical_breaches:
        return

    # Use the first critical breach for the SMS cause.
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

    # Check whether an initial critical SMS already exists.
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

    # Find the operator's registered mobile number.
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
# USER AUTHORIZATION
# ==========================================

def get_authenticated_user():
    """Validate the Bearer token and return the authenticated user."""

    auth_header = request.headers.get("Authorization", "")

    if not auth_header.startswith("Bearer "):
        print("AUTH DEBUG: Missing or invalid Authorization header")
        return None, (jsonify(message="Authentication required"), 401)

    token = auth_header.split(" ", 1)[1]

    serializer = URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"],
        salt="swams-auth"
    )

    try:
        data = serializer.loads(token, max_age=28800)
        user = db.session.get(User, data.get("user_id"))

    except BadSignature:
        print("AUTH DEBUG: Invalid or expired token")
        return None, (jsonify(message="Invalid or expired token"), 401)

    if user is None:
        print("AUTH DEBUG: User not found")
        return None, (jsonify(message="User not found"), 401)

    return user, None


def token_required(f):
    """Allow any authenticated user."""

    @wraps(f)
    def decorated(*args, **kwargs):

        user, error = get_authenticated_user()

        if error:
            return error

        print("\n========== TOKEN ACCESS GRANTED ==========")
        print("PATH:", request.path)
        print("ENDPOINT:", request.endpoint)
        print("USER:", user.username)
        print("ROLE:", user.role)
        print("==========================================\n")

        return f(*args, **kwargs)

    return decorated


def admin_required(f):
    """Allow administrators only."""

    @wraps(f)
    def decorated(*args, **kwargs):

        user, error = get_authenticated_user()

        if error:
            return error

        if user.role != "admin":

            print("\n========== ADMIN ACCESS DENIED ==========")
            print("PATH:", request.path)
            print("ENDPOINT:", request.endpoint)
            print("USER:", user.username)
            print("ROLE:", user.role)
            print("=========================================\n")

            return jsonify(message="Admin access required"), 403

        print("\n========== ADMIN ACCESS GRANTED ==========")
        print("PATH:", request.path)
        print("USER:", user.username)
        print("==========================================\n")

        return f(*args, **kwargs)

    return decorated


# ==========================================
# ALERT FILTER HELPERS
# ==========================================

def parse_date(value):
    if not value:
        return None

    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def build_alert_query(start_date=None, end_date=None, parameter=None):

    query = AlertIncident.query

    if start_date:
        start_datetime = datetime.combine(start_date, time.min)
        query = query.filter(
            AlertIncident.detected_at >= start_datetime
        )

    if end_date:
        end_datetime = datetime.combine(
            end_date + timedelta(days=1),
            time.min,
        )
        query = query.filter(
            AlertIncident.detected_at < end_datetime
        )

    if parameter and parameter.lower() in {
        "ph", "temperature", "turbidity"
    }:
        query = query.filter(
            AlertIncident.parameters.any(
                func.lower(IncidentParameter.parameter) == parameter.lower()
            )
        )

    return query


def get_alert_date_range():

    today = date.today()
    period = request.args.get("period", "30days").strip().lower()

    if period == "30days":
        return today - timedelta(days=29), today, None

    if period == "custom":

        start_date = parse_date(request.args.get("from"))
        end_date = parse_date(request.args.get("to"))

        if not start_date or not end_date:
            return None, None, "Custom range requires valid from and to dates."

        if start_date > end_date:
            return None, None, "'From' date must be on or before 'To' date."

        if (end_date - start_date).days > 366:
            return None, None, "Please select a date range of 367 days or less."

        return start_date, end_date, None

    return None, None, "Invalid period. Use custom."


def serialize_alert(incident):

    return {
        "id": incident.id,
        "pond_id": incident.pond_id,
        "detected_at": (
            incident.detected_at.isoformat()
            if incident.detected_at else None
        ),
        "last_updated_at": (
            incident.last_updated_at.isoformat()
            if incident.last_updated_at else None
        ),
        "acknowledged_at": (
            incident.acknowledged_at.isoformat()
            if incident.acknowledged_at else None
        ),
        "recovered_at": (
            incident.recovered_at.isoformat()
            if incident.recovered_at else None
        ),
        "status": incident.status,
        "parameters": [
            {
                "parameter": p.parameter,
                "first_detected_at": (
                    p.first_detected_at.isoformat()
                    if p.first_detected_at else None
                ),
                "last_updated_at": (
                    p.last_updated_at.isoformat()
                    if p.last_updated_at else None
                ),
                "latest_value": p.latest_value,
                "severity": p.severity,
                "direction": p.direction,
                "recovered_at": (
                    p.recovered_at.isoformat()
                    if p.recovered_at else None
                ),
            }
            for p in incident.parameters
        ],
    }

# ==========================================
# DASHBOARD
# ==========================================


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
# FILTERED ALERT HISTORY API
# ==========================================

@main.get("/api/alerts")
@token_required
def alerts():

    start_date, end_date, error = get_alert_date_range()

    if error:
        return jsonify(error=error), 400

    parameter = request.args.get("parameter", "").strip().lower()

    query = build_alert_query(
        start_date=start_date,
        end_date=end_date,
        parameter=parameter,
    )

    records = query.order_by(
        AlertIncident.detected_at.desc(),
        AlertIncident.id.desc(),
    ).all()

    return jsonify(
        alerts=[serialize_alert(alert) for alert in records],
        total=len(records),
        period=request.args.get("period", "30days").lower(),
        start_date=start_date.isoformat() if start_date else None,
        end_date=end_date.isoformat() if end_date else None,
    )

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



# ==========================================
# USER AUTHENTICATION
# ==========================================

@main.post("/api/auth/login")
def login():

    data = request.get_json(silent=True) or {}

    username = str(data.get("username", "")).strip()
    password = data.get("password", "")

    if not username or not isinstance(password, str) or not password:
        return jsonify(message="Username and password are required"), 400

    user = User.query.filter_by(username=username).first()

    if user is None or not user.check_password(password):
        return jsonify(message="Invalid username or password"), 401

    serializer = URLSafeTimedSerializer(
        current_app.config["SECRET_KEY"],
        salt="swams-auth"
    )

    token = serializer.dumps({"user_id": user.id})

    return jsonify(
        message="Login successful",
        token=token,
        user={
            "id": user.id,
            "username": user.username,
            "role": user.role
        }
    ), 200


# ==========================================
# CHANGE PASSWORD
# ANY AUTHENTICATED USER
# ==========================================

@main.put("/api/auth/change-password")
def change_password():

    # Authenticate the user using the existing Bearer token.
    user, error = get_authenticated_user()

    if error:
        return error

    data = request.get_json(silent=True) or {}

    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")

    # Validate required fields.
    if (
        not isinstance(current_password, str)
        or not isinstance(new_password, str)
        or not current_password
        or not new_password
    ):
        return jsonify(
            message="Current password and new password are required."
        ), 400

    # Require at least 8 characters.
    if len(new_password) < 8:
        return jsonify(
            message="New password must contain at least 8 characters."
        ), 400

    # Verify the user's current password.
    if not user.check_password(current_password):
        return jsonify(
            message="Your current password is incorrect."
        ), 400

    # Prevent changing to the same password.
    if user.check_password(new_password):
        return jsonify(
            message="Your new password must be different from your current password."
        ), 400

    try:
        # Hash and save the new password.
        user.set_password(new_password)
        db.session.commit()

        return jsonify(
            message="Password changed successfully."
        ), 200

    except Exception:
        db.session.rollback()

        current_app.logger.exception(
            "Password change failed for user ID %s", user.id
        )

        return jsonify(
            message="Unable to change password. Please try again."
        ), 500


# ==========================================
# CHANGE USERNAME
# ANY AUTHENTICATED USER
# ==========================================

@main.put("/api/auth/change-username")
def change_username():

    user, error = get_authenticated_user()

    if error:
        return error

    data = request.get_json(silent=True) or {}

    current_password = data.get("current_password", "")
    new_username = data.get("new_username", "")

    if (
        not isinstance(current_password, str)
        or not current_password
        or not isinstance(new_username, str)
    ):
        return jsonify(
            message="New username and current password are required."
        ), 400

    new_username = new_username.strip()

    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,30}", new_username):
        return jsonify(
            message="Username must be 3-30 characters and may contain only letters, numbers, dots, underscores, and hyphens."
        ), 400

    if not user.check_password(current_password):
        return jsonify(
            message="Your current password is incorrect."
        ), 400

    existing_user = User.query.filter(
        func.lower(User.username) == new_username.lower(),
        User.id != user.id,
    ).first()

    if existing_user:
        return jsonify(
            message="That username is already taken."
        ), 409

    try:
        user.username = new_username
        db.session.commit()

        return jsonify(
            message="Username changed successfully. Please log in again to refresh your account details.",
            username=user.username,
        ), 200

    except Exception:
        db.session.rollback()
        current_app.logger.exception(
            "Username change failed for user ID %s", user.id
        )
        return jsonify(
            message="Unable to change username. Please try again."
        ), 500


# ==========================================
# GET THRESHOLDS
# ADMIN AND OPERATOR CAN VIEW
# ==========================================

@main.get("/api/settings/thresholds")
@token_required
def get_threshold_settings():

    thresholds = Threshold.query.all()

    result = {
        item.parameter.lower(): {
            "safe_min": item.safe_min,
            "safe_max": item.safe_max,
            "warning_min": item.warning_min,
            "warning_max": item.warning_max
        }
        for item in thresholds
    }

    return jsonify(result), 200

# ==========================================
# GET THRESHOLDS FOR ESP32
# ==========================================

@main.get("/api/device/thresholds")
def get_device_thresholds():

    key = request.headers.get("X-Device-Key")

    if key != current_app.config["DEVICE_API_KEY"]:
        return jsonify(error="unauthorized"), 401

    return jsonify(get_limits()), 200


# ==========================================
# UPDATE THRESHOLDS
# ADMIN ONLY
# ==========================================


@main.put("/api/settings/thresholds")
@admin_required
def update_threshold_settings():

    data = request.get_json(silent=True) or {}
    allowed_parameters = ("ph", "temperature", "turbidity")

    updates = []

    for parameter in allowed_parameters:

        if parameter not in data:
            continue

        values = data[parameter]

        if not isinstance(values, dict):
            return jsonify(message=f"Invalid settings for {parameter}"), 400

        threshold = Threshold.query.filter_by(
            parameter=parameter
        ).first()

        try:
            safe_min = float(values["safe_min"])
            safe_max = float(values["safe_max"])

            warning_min = (
                float(values["warning_min"])
                if "warning_min" in values and values["warning_min"] is not None
                else (
                    None if "warning_min" in values
                    else threshold.warning_min if threshold else None
                )
            )

            warning_max = (
                float(values["warning_max"])
                if "warning_max" in values and values["warning_max"] is not None
                else (
                    None if "warning_max" in values
                    else threshold.warning_max if threshold else None
                )
            )

        except (KeyError, TypeError, ValueError):
            return jsonify(message=f"Invalid range for {parameter}"), 400

        numbers = [safe_min, safe_max]
        numbers.extend(
            value for value in (warning_min, warning_max)
            if value is not None
        )

        if not all(math.isfinite(value) for value in numbers):
            return jsonify(message="Values must be finite numbers"), 400

        if safe_min >= safe_max:
            return jsonify(
                message=f"Minimum must be lower than maximum for {parameter}"
            ), 400

        if warning_min is not None and warning_min >= safe_min:
            return jsonify(
                message=f"Warning minimum must be lower than safe minimum for {parameter}"
            ), 400

        if warning_max is not None and warning_max <= safe_max:
            return jsonify(
                message=f"Warning maximum must be higher than safe maximum for {parameter}"
            ), 400

        if parameter == "ph":
            if safe_min < 0 or safe_max > 14:
                return jsonify(message="pH must be between 0 and 14"), 400
            if warning_min is not None and warning_min < 0:
                return jsonify(message="pH warning minimum cannot be below 0"), 400
            if warning_max is not None and warning_max > 14:
                return jsonify(message="pH warning maximum cannot exceed 14"), 400

        if parameter == "temperature":
            if safe_min < -10 or safe_max > 60:
                return jsonify(message="Invalid temperature range"), 400
            if warning_min is not None and warning_min < -10:
                return jsonify(message="Invalid warning temperature minimum"), 400
            if warning_max is not None and warning_max > 60:
                return jsonify(message="Invalid warning temperature maximum"), 400

        if parameter == "turbidity":
            if safe_min < 0 or (warning_min is not None and warning_min < 0):
                return jsonify(message="Turbidity cannot be negative"), 400
            if warning_max is not None and warning_max < 0:
                return jsonify(message="Turbidity warning maximum cannot be negative"), 400

        updates.append((
            parameter, safe_min, safe_max, warning_min, warning_max
        ))

    for parameter, safe_min, safe_max, warning_min, warning_max in updates:

        threshold = Threshold.query.filter_by(
            parameter=parameter
        ).first()

        if threshold is None:
            threshold = Threshold(parameter=parameter)
            db.session.add(threshold)

        threshold.safe_min = safe_min
        threshold.safe_max = safe_max
        threshold.warning_min = warning_min
        threshold.warning_max = warning_max

    db.session.commit()

    return jsonify(
        message="Threshold settings saved successfully"
    ), 200


# ==========================================
# OPERATOR ACCOUNT HELPER
# ==========================================

def get_operator_account():

    operators = User.query.filter_by(role="operator").all()

    if not operators:
        return None, (
            jsonify(message="No operator account found."),
            404,
        )

    if len(operators) > 1:
        return None, (
            jsonify(
                message="Multiple operator accounts found. "
                        "Please configure which operator receives SMS alerts."
            ),
            409,
        )

    return operators[0], None


# ==========================================
# GET OPERATOR MOBILE NUMBER
# ADMIN AND OPERATOR
# ==========================================

@main.get("/api/settings/operator-mobile")
def get_operator_mobile():

    user, error = get_authenticated_user()

    if error:
        return error

    if user.role not in ["admin", "operator"]:
        return jsonify(message="Access denied."), 403

    operator, error = get_operator_account()

    if error:
        return error

    return jsonify(
        username=operator.username,
        mobile_number=operator.mobile_number or "",
    ), 200


# ==========================================
# UPDATE OPERATOR MOBILE NUMBER
# ADMIN AND OPERATOR
# ==========================================

@main.put("/api/settings/operator-mobile")
def update_operator_mobile():

    user, error = get_authenticated_user()

    if error:
        return error

    if user.role not in ["admin", "operator"]:
        return jsonify(message="Access denied."), 403

    data = request.get_json(silent=True) or {}

    current_password = data.get("current_password", "")

    if not isinstance(current_password, str) or not current_password:
        return jsonify(
            message="Current password is required."
        ), 400

    if not user.check_password(current_password):
        return jsonify(
            message="Your current password is incorrect."
        ), 400

    mobile_number = str(data.get("mobile_number", "")).strip()

    if not re.fullmatch(r"\+639\d{9}", mobile_number):
        return jsonify(
            message="Enter a valid Philippine mobile number "
                    "in the format +639XXXXXXXXX."
        ), 400

    operator, error = get_operator_account()

    if error:
        return error

    operator.mobile_number = mobile_number

    db.session.commit()

    return jsonify(
        message="Operator mobile number saved successfully.",
        username=operator.username,
        mobile_number=operator.mobile_number,
    ), 200


# ==========================================
# ESP32 SMS COMMAND QUEUE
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
                command.message.startswith("SWaMS ALERT:")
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