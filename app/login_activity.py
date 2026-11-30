"""Shared login history and weekly, repeat-safe sign-in reminder delivery."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import uuid

from flask import current_app, has_request_context, request
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError

from .extensions import db
from .models import LoginLog, MbaReminderState, MbaSecurityEvent, MbaUser, UserActivityLog, db_session
from .mail import mail_is_configured, send_email

LOCAL_ZONE = ZoneInfo('Africa/Johannesburg')


def utc(value):
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def record_login(orm_session, user_id):
    """Join the existing LoginLog history from both workspaces; caller commits."""
    orm_session.execute(LoginLog.__table__.insert().values(
        log_id=str(uuid.uuid4()), user_id=user_id,
        login_at=datetime.now(timezone.utc),
        ip_address=(request.remote_addr or '')[:64] if has_request_context() else None,
        user_agent=request.user_agent.string[:500] if has_request_context() else None,
    ))


def login_activity_rows(now=None, include_demo=True):
    now = utc(now or datetime.now(timezone.utc))
    latest = {}
    # Include historical MBA and Ethics sign-ins, not just new LoginLog rows.
    for user_id, timestamp in db_session.query(LoginLog.user_id, func.max(LoginLog.login_at)).group_by(LoginLog.user_id):
        latest[user_id] = utc(timestamp)
    for user_id, timestamp in db_session.query(UserActivityLog.user_id, func.max(UserActivityLog.timestamp)).filter(
        UserActivityLog.action.in_(['login', 'sso_login'])
    ).group_by(UserActivityLog.user_id):
        latest[user_id] = max(latest.get(user_id) or utc(timestamp), utc(timestamp))
    mba_latest = dict(db.session.query(MbaSecurityEvent.user_email, func.max(MbaSecurityEvent.occurred_at)).filter_by(
        event_type='login_succeeded'
    ).group_by(MbaSecurityEvent.user_email))
    result = []
    for user in MbaUser.query.filter(MbaUser.is_active.is_(True), or_(MbaUser.mba_access.is_(True), MbaUser.ethics_access.is_(True))).order_by(MbaUser.email):
        if not include_demo and user.email.lower().endswith(('.test', '.invalid', '@example.com', '@example.org', '@example.net')):
            continue
        stamps = [stamp for stamp in (latest.get(user.legacy_user_id), utc(mba_latest.get(user.email))) if stamp]
        last_login = max(stamps) if stamps else None
        days = max(0, (now - last_login).days) if last_login else None
        elapsed = 'Never signed in' if days is None else 'Today' if days == 0 else f'{days} day(s) ago'
        result.append({'id': user.id, 'email': user.email,
                       'name': ' '.join(filter(None, (user.first_name, user.last_name))) or user.email,
                       'last_login': last_login.astimezone(LOCAL_ZONE) if last_login else None,
                       'elapsed': elapsed, 'days': days})
    return result


def send_weekly_login_reminders(*, dry_run=True, now=None):
    now = utc(now or datetime.now(timezone.utc))
    year, week, _ = now.astimezone(LOCAL_ZONE).isocalendar()
    report = {'preview': [], 'sent': [], 'failed': [], 'already_processed': []}
    base_url = (current_app.config.get('PUBLIC_BASE_URL') or '').rstrip('/')
    for row in login_activity_rows(now, include_demo=False):
        key = f'login-weekly:{year}-W{week:02d}:{row["id"]}'
        if MbaReminderState.query.filter_by(reminder_key=key).first():
            report['already_processed'].append(row['email'])
            continue
        if dry_run:
            report['preview'].append({'email': row['email'], 'last_login': row['last_login'].isoformat() if row['last_login'] else None, 'elapsed': row['elapsed']})
            continue
        if not mail_is_configured() or not base_url:
            report['failed'].append({'email': row['email'], 'reason': 'SMTP or PUBLIC_BASE_URL is not configured'})
            continue
        claim = MbaReminderState(reminder_key=key)
        db.session.add(claim)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            report['already_processed'].append(row['email'])
            continue
        history = ('You have never signed in to the JBS MBA and Ethics portal.' if row['last_login'] is None else
                   f'You last signed in on {row["last_login"]:%d %B %Y at %H:%M} SAST ({row["elapsed"]}).')
        body = f'Hello {row["name"]},\n\n{history}\n\nPlease sign in to review your work and outstanding tasks:\n{base_url}/login\n\nThis is your weekly JBS sign-in reminder.'
        if send_email(row['email'], 'Your weekly JBS sign-in reminder', body):
            claim.last_sent_at = now.replace(tzinfo=None)
            db.session.commit()
            report['sent'].append(row['email'])
        else:
            db.session.delete(claim)
            db.session.commit()
            report['failed'].append({'email': row['email'], 'reason': 'Email delivery unavailable'})
    return report
