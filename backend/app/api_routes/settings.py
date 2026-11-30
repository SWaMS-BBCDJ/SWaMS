
import re

from flask import jsonify, request

from app import db
from app.api_routes import main
from app.api_routes.helpers import (
    get_authenticated_user,
    get_operator_account,
)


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
