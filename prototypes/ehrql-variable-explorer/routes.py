from flask import Blueprint, render_template

bp = Blueprint("ehrql_variable_explorer", __name__)


@bp.route("/")
def index():
    return render_template(
        "ehrql-variable-explorer/index.html", title="ehrQL variable explorer"
    )
