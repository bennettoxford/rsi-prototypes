from flask import Blueprint, jsonify
from shared.snomed_api import snomed_bp

api_bp = Blueprint("shared_api", __name__)


@api_bp.route("/ping")
def ping():
    """Health endpoint for prototypes to call."""
    return jsonify({"ok": True, "source": "shared-api"})


# Register the SNOMED blueprint as a child of the shared API blueprint so
# callers only need to register `api_bp` on the app. This exposes the
# SNOMED endpoints under /api/snomed when `api_bp` is registered with
# url_prefix="/api" in the application.
api_bp.register_blueprint(snomed_bp, url_prefix="/snomed")
