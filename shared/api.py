from flask import Blueprint, jsonify

api_bp = Blueprint("shared_api", __name__)


@api_bp.route("/ping")
def ping():
    """Health endpoint for prototypes to call."""
    return jsonify({"ok": True, "source": "shared-api"})
