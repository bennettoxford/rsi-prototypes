from flask import Blueprint, render_template

bp = Blueprint("gbd_codelist_navigator", __name__)


@bp.route("/")
def index():
    return render_template(
        "gbd-codelist-navigator/index.html", title="GBD codelist navigator"
    )
