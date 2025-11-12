from flask import Blueprint, render_template

bp = Blueprint("codelist_explorer", __name__)


@bp.route("/")
def index():
    return render_template("codelist-explorer/index.html", title="Codelist explorer")
