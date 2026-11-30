"""Failure pages that do not depend on authentication or a healthy database."""

from pathlib import Path
import uuid

from flask import jsonify, request
from werkzeug.exceptions import HTTPException, InternalServerError, default_exceptions

MESSAGES = {
    400: ('Check your request', 'Refresh the page and try again. Your form or security token may have expired.'),
    401: ('Please sign in', 'Sign in to continue to this page.'),
    403: ('Access restricted', 'Your account does not have permission to open this page.'),
    404: ('Page not found', 'This page may have moved, or the link may be incorrect.'),
    405: ('Action unavailable', 'This page does not support that action.'),
    409: ('Something changed', 'Refresh the page to get the latest information before trying again.'),
    413: ('Upload too large', 'Reduce the size of your attachments and try again.'),
    422: ('Check your information', 'Some of the submitted information could not be accepted.'),
    429: ('Please wait a moment', 'Too many requests were made. Wait a little before trying again.'),
    500: ('Something went wrong', 'We could not complete this request. If you submitted a form, check its status before submitting again.'),
    502: ('Connection interrupted', 'A required service could not be reached. Please try again shortly.'),
    503: ('Temporarily unavailable', 'The service is temporarily unavailable. Please try again shortly.'),
    504: ('The request took too long', 'A required service did not respond in time. Please try again shortly.'),
}


def register_error_pages(app, rollback=None):
    template = app.jinja_env.from_string((Path(__file__).parent / 'templates' / 'errors' / 'error.html').read_text(encoding='utf-8'))

    def render_error(error):
        code = error.code if isinstance(error, HTTPException) else 500
        reference = uuid.uuid4().hex[:12]
        if code >= 500 and rollback:
            try:
                rollback()
            except Exception:
                app.logger.warning('Unable to roll back failed request %s', reference)
        if code >= 500:
            app.logger.error('Request failed [%s]: %s %s', reference, request.method, request.path,
                             exc_info=getattr(error, 'original_exception', None))
        title, message = MESSAGES.get(code, ('Request could not be completed', 'Check the address or try again shortly.'))
        response = error.get_response() if isinstance(error, HTTPException) else InternalServerError().get_response()
        wants_json = response.is_json or request.path.startswith('/api') or '/api/' in request.path or request.accept_mimetypes.best == 'application/json'
        if wants_json:
            response.set_data(jsonify(error=title, message=message, status=code, reference=reference).get_data())
            response.content_type = 'application/json'
        else:
            # Deliberately bypass context processors: error pages must work
            # when the user database or dashboard context cannot be loaded.
            response.set_data(template.render(code=code, title=title, message=message, reference=reference))
            response.content_type = 'text/html; charset=utf-8'
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Request-Reference'] = reference
        if code in {429, 503}:
            response.headers.setdefault('Retry-After', '60')
        return response

    app.register_error_handler(HTTPException, render_error)
    app.register_error_handler(500, render_error)
    app.extensions['jbs_error_response'] = render_error

    @app.after_request
    def polish_explicit_error_responses(response):
        needs_page = response.status_code >= 400 and response.mimetype in {'text/html', 'text/plain'}
        needs_safe_json = response.status_code >= 500 and response.is_json
        if (needs_page or needs_safe_json) and not response.headers.get('X-Request-Reference'):
            error = default_exceptions.get(response.status_code, InternalServerError)()
            error.response = response
            return render_error(error)
        return response
