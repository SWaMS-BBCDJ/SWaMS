
import re

from flask import current_app, jsonify, request
from itsdangerous import URLSafeTimedSerializer
from sqlalchemy import func

from app import db
from app.models import User
from app.api_routes import main
from app.api_routes.helpers import get_authenticated_user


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
