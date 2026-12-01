
from flask import jsonify, request

from app.models import AlertIncident
from app.api_routes import main
from app.api_routes.helpers import (
    token_required,
    get_alert_date_range,
    build_alert_query,
    serialize_alert,
)


@main.get("/api/alerts")
@token_required
def alerts():
    (
        start_date,
        end_date,
        start_time,
        end_time,
        error,
    ) = get_alert_date_range()

    if error:
        return jsonify(error=error), 400

    parameter = request.args.get("parameter", "").strip().lower()

    query = build_alert_query(
        start_date=start_date,
        end_date=end_date,
        start_time=start_time,
        end_time=end_time,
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
        start_time=start_time.isoformat() if start_time else None,
        end_time=end_time.isoformat() if end_time else None,
    )