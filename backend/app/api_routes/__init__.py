
from flask import Blueprint

main = Blueprint("main", __name__)

# Import route modules so their endpoints register on the blueprint.
from app.api_routes import auth
from app.api_routes import readings
from app.api_routes import alerts
from app.api_routes import thresholds
from app.api_routes import sms
from app.api_routes import settings
