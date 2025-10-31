from flask import Blueprint, render_template

bp = Blueprint('db_report_mockup', __name__)


@bp.route('/')
def index():
    return render_template('db-report-mockup/index.html', title="DB report mockup")

