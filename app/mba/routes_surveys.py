"""Native MBA survey routes sharing the Ethics survey storage and handlers."""

from functools import wraps
from pathlib import Path

from flask import abort, current_app
from flask_login import current_user, login_required
from jinja2 import ChoiceLoader, FileSystemLoader

from .route_support import mba_bp


def survey_access(*roles):
    def decorate(view):
        @login_required
        @wraps(view)
        def guarded(*args, **kwargs):
            if current_user.system_name != 'mba' or not current_user.is_active or not current_user.mba_access or current_user.role not in roles:
                abort(403)
            from ..ethics_production_app import get_mounted_app
            ethics = get_mounted_app()
            if not current_app.extensions.get('mba_survey_templates'):
                folder = Path(__file__).resolve().parents[1] / 'ethics_production_app' / 'templates'
                current_app.jinja_loader = ChoiceLoader([current_app.jinja_loader, FileSystemLoader(str(folder))])
                current_app.extensions['mba_survey_templates'] = True
            runtime = ethics.view_functions['survey_builder'].__wrapped__.__globals__
            current_app.jinja_env.globals.update(survey_url_for=runtime['survey_url_for'], answer_types=runtime['ANSWER_TYPES'])
            try:
                return view(ethics, *args, **kwargs)
            finally:
                from ..models import db_session
                db_session.remove()
        return guarded
    return decorate


@mba_bp.context_processor
def survey_workspace():
    return {'survey_workspace': 'mba'}


@mba_bp.route('/admin/survey-builder', methods=['GET', 'POST'])
@survey_access('admin', 'main_admin')
def survey_builder(ethics):
    return ethics.view_functions['survey_builder'].__wrapped__()


@mba_bp.route('/admin/surveys/<survey_id>/responses')
@survey_access('admin', 'main_admin')
def survey_responses(ethics, survey_id):
    return ethics.view_functions['survey_responses'].__wrapped__(survey_id)


@mba_bp.route('/admin/surveys/<survey_id>/responses.csv')
@survey_access('admin', 'main_admin')
def survey_responses_csv(ethics, survey_id):
    return ethics.view_functions['survey_responses_csv'].__wrapped__(survey_id)


@mba_bp.route('/surveys')
@survey_access('student')
def student_surveys(ethics):
    return ethics.view_functions['student_surveys'].__wrapped__()


@mba_bp.route('/surveys/<survey_id>', methods=['GET', 'POST'])
@survey_access('student')
def complete_survey(ethics, survey_id):
    return ethics.view_functions['complete_survey'].__wrapped__(survey_id)


@mba_bp.route('/admin/surveys/<survey_id>/responses/<response_id>/files/<int:question_index>')
@survey_access('admin', 'main_admin')
def survey_file(ethics, survey_id, response_id, question_index):
    return ethics.view_functions['survey_file'].__wrapped__(survey_id, response_id, question_index)
