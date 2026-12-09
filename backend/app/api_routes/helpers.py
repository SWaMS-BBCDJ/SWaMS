
import hmac
from functools import wraps
import re

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from flask import current_app, jsonify, request
from itsdangerous import URLSafeTimedSerializer, BadSignature
from sqlalchemy import func

from app import db
from app.models import User, AlertIncident, IncidentParameter


def device_key_required(f):
    """Require a configured device key and a matching X-Device-Key header."""

    @wraps(f)
    def decorated(*args, **kwargs):
        expected_key = current_app.config.get("DEVICE_API_KEY")
        provided_key = request.headers.get("X-Device-Key")

        if (
            not isinstance(expected_key, str)
            or not expected_key.strip()
            or not isinstance(provided_key, str)
            or not provided_key.strip()
            or not hmac.compare_digest(provided_key, expected_key)
        ):
            return jsonify(error="unauthorized"), 401

        return f(*args, **kwargs)

    return decorated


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


def parse_date(value):
    if not value:
        return None

    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


PH_TIMEZONE = ZoneInfo("Asia/Manila")


def parse_time(value):
    if not value:
        return None

    try:
        return time.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def to_utc_naive(local_datetime):
    """Convert Philippine local time to UTC-naive for database comparison."""

    return (
        local_datetime
        .replace(tzinfo=PH_TIMEZONE)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )


def build_alert_query(
    start_date=None,
    end_date=None,
    start_time=None,
    end_time=None,
    parameter=None,
):
    query = AlertIncident.query

    if start_date:
        local_start = datetime.combine(
            start_date,
            start_time or time.min,
        )

        utc_start = to_utc_naive(local_start)

        query = query.filter(
            AlertIncident.detected_at >= utc_start
        )

    if end_date:
        local_end = datetime.combine(
            end_date,
            end_time or time.max,
        )

        utc_end = to_utc_naive(local_end)

        query = query.filter(
            AlertIncident.detected_at <= utc_end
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
    today = datetime.now(PH_TIMEZONE).date()

    period = request.args.get(
        "period", "30days"
    ).strip().lower()

    if period == "30days":
        return today - timedelta(days=29), today, None, None, None

    if period == "custom":
        from_value = request.args.get("from", "").strip()
        to_value = request.args.get("to", "").strip()

        start_date = parse_date(from_value)
        end_date = parse_date(to_value)

        start_time_value = request.args.get("from_time", "").strip()
        end_time_value = request.args.get("to_time", "").strip()

        if from_value and start_date is None:
            return None, None, None, None, "Invalid start date."

        if to_value and end_date is None:
            return None, None, None, None, "Invalid end date."

        if not start_date and not end_date:
            return (
                None, None, None, None,
                "Please select at least one date."
            )

        if start_time_value and not start_date:
            return (
                None, None, None, None,
                "A start time requires a start date."
            )

        if end_time_value and not end_date:
            return (
                None, None, None, None,
                "An end time requires an end date."
            )

        if start_date and end_date:
            if start_date > end_date:
                return (
                    None, None, None, None,
                    "'From' date must be on or before 'To' date."
                )

            if (end_date - start_date).days > 366:
                return (
                    None, None, None, None,
                    "Please select a date range of 367 days or less."
                )

        start_time = parse_time(start_time_value)
        end_time = parse_time(end_time_value)

        if start_time_value and start_time is None:
            return None, None, None, None, "Invalid start time."

        if end_time_value and end_time is None:
            return None, None, None, None, "Invalid end time."

        if start_date and end_date:
            effective_start = datetime.combine(
                start_date,
                start_time or time.min,
            )

            effective_end = datetime.combine(
                end_date,
                end_time or time.max,
            )

            if effective_start > effective_end:
                return (
                    None, None, None, None,
                    "The start date and time must be before the end date and time."
                )

        return start_date, end_date, start_time, end_time, None

    return None, None, None, None, "Invalid period. Use custom."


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
