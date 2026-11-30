import json

from flask import has_request_context, request

from .extensions import db
from .models import MbaSecurityEvent
from .models.helpers import normalize_email


def client_ip():
    if not has_request_context():
        return None
    forwarded_for = request.headers.get("X-Forwarded-For", "")
    return (forwarded_for.split(",", 1)[0].strip() or request.remote_addr or "unknown")[:64]


def record_security_event(
    event_type,
    message,
    *,
    severity="info",
    user_email=None,
    status_code=None,
    details=None,
    commit=False,
):
    """Record a bounded security event without storing request bodies or secrets."""
    event = MbaSecurityEvent(**_event_values(
        event_type,
        message,
        severity=severity,
        user_email=user_email,
        status_code=status_code,
        details=details,
    ))
    db.session.add(event)
    if commit:
        db.session.commit()
    return event


def _event_values(event_type, message, *, severity="info", user_email=None, status_code=None, details=None):
    return {
        "event_type": str(event_type or "unknown")[:80],
        "severity": str(severity or "info")[:20],
        "user_email": normalize_email(user_email) or None,
        "method": request.method[:12] if has_request_context() else None,
        "path": request.path[:500] if has_request_context() else None,
        "status_code": status_code,
        "ip_address": client_ip(),
        "user_agent": (request.headers.get("User-Agent") or "")[:255] if has_request_context() else None,
        "message": str(message or "Security event")[:500],
        "details": json.dumps(details, default=str)[:4000] if isinstance(details, (dict, list, tuple)) else (str(details)[:4000] if details else None),
    }


def record_security_event_independent(
    event_type,
    message,
    *,
    severity="info",
    user_email=None,
    status_code=None,
    details=None,
):
    """Write an audit row without committing a route's ORM transaction."""
    values = _event_values(
        event_type,
        message,
        severity=severity,
        user_email=user_email,
        status_code=status_code,
        details=details,
    )
    with db.engine.begin() as connection:
        connection.execute(MbaSecurityEvent.__table__.insert().values(**values))
