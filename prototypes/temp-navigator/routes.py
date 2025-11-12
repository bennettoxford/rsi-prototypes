from flask import Blueprint, render_template

bp = Blueprint('temp_navigator', __name__)


@bp.route('/')
def index():
    return render_template('temp-navigator/index.html', title="TEMP navigator")

