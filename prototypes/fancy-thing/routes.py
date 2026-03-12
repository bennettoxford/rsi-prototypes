from flask import Blueprint, render_template

bp = Blueprint("fancy_thing", __name__)


@bp.route("/")
def index():
    return render_template("fancy-thing/index.html", title="Fancy thing")
