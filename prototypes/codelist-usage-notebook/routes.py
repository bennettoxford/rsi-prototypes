from flask import Blueprint, render_template, send_from_directory

bp = Blueprint("codelist_usage_notebook", __name__)


@bp.route("/")
def index():
    return render_template(
        "codelist-usage-notebook/index.html", title="Codelist Usage Notebook"
    )


@bp.route("/assets/<path:path>")
def assets(path):
    return send_from_directory("static/codelist-usage-notebook/assets", path)


@bp.route("/public/<path:path>")
def public(path):
    return send_from_directory("static/codelist-usage-notebook/public", path)


@bp.route("/manifest.json")
def manifest():
    return send_from_directory("static/codelist-usage-notebook/", "manifest.json")
