from flask import Blueprint, render_template

bp = Blueprint("calculator", __name__)


@bp.route("/")
def index():
    return render_template("calculator/index.html", title="Calculator")
