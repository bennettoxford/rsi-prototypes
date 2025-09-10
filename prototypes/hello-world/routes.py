from flask import Blueprint, render_template

bp = Blueprint("hello_world", __name__)


@bp.route("/")
def index():
    return render_template("hello-world/index.html", title="Hello world")
