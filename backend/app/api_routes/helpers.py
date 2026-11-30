
from functools import wraps
import re

from datetime import date, datetime, time, timedelta

from flask import current_app, jsonify, request
from itsdangerous import URLSafeTimedSerializer, BadSignature
from sqlalchemy import func

from app import db
from app.models import User, AlertIncident, IncidentParameter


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
