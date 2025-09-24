from flask import Blueprint, render_template

bp = Blueprint("snomed_lookup", __name__)


@bp.route("/")
def index():
    return render_template("snomed-lookup/index.html", title="SNOMED lookup")
