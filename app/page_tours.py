"""Attach the same accessible, account-specific page help to both workspaces."""
import hashlib
import hmac
from html import escape
from pathlib import Path

from flask import request, session


def register_page_tours(app, *, legacy=False):
    @app.after_request
    def attach_page_tour(response):
        if (request.method != 'GET' or response.status_code != 200
                or response.mimetype != 'text/html' or response.is_streamed
                or response.headers.get('Content-Disposition')):
            return response
        if legacy:
            identity = session.get('id') if session.get('loggedin') else None
            role = session.get('role', 'user')
            workspace = 'ethics'
        else:
            from flask_login import current_user
            if not current_user.is_authenticated:
                return response
            identity = current_user.get_id()
            role = getattr(current_user, 'role', 'user')
            workspace = getattr(current_user, 'system_name', 'mba')
        if not identity:
            return response
        html = response.get_data(as_text=True)
        if '</body>' not in html.lower() or 'data-jbs-page-tour' in html:
            return response
        # Browser preferences belong to one account without exposing its ID/email.
        key = str(app.secret_key or 'jbs-page-help').encode()
        account = hmac.new(key, str(identity).encode(), hashlib.sha256).hexdigest()[:24]
        assets = Path(__file__).parent / 'static'
        version = max((assets / 'js/page-tours.js').stat().st_mtime_ns,
                      (assets / 'css/page-tours.css').stat().st_mtime_ns)
        tags = (f'<link rel="stylesheet" href="/static/css/page-tours.css?v={version}">'
                f'<script defer src="/static/js/page-tours.js?v={version}" data-jbs-page-tour '
                f'data-account="{account}" data-role="{escape(str(role), quote=True)}" '
                f'data-workspace="{escape(str(workspace), quote=True)}"></script>')
        end = html.lower().rfind('</body>')
        response.set_data(html[:end] + tags + html[end:])
        response.headers['Cache-Control'] = 'private, no-store'
        return response
