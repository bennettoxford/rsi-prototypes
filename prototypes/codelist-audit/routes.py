from flask import Blueprint, render_template

bp = Blueprint('codelist_audit', __name__)


@bp.route('/')
def index():
    return render_template('codelist-audit/index.html', title="Codelist audit")

