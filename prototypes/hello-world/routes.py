from flask import Blueprint, render_template

# The blueprint object must be named `bp` for the main app to find it.
bp = Blueprint("hello_world", __name__, url_prefix="/hello-world", template_folder=".")


@bp.route("/")
def index():
    return render_template("index.html", title="Hello World Prototype")
