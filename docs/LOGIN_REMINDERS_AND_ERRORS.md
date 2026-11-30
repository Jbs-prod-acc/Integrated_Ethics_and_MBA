# Login reminders and graceful failures

MBA Admin/Main Admin can open **Login Activity** to view shared MBA/Ethics login history. A user's last login includes historical successful login records from both workspaces. Accounts with no recorded successful sign-in show **Never signed in**. Opening pages does not count as a new login.

Weekly reminder emails include either the never-signed-in notice or the actual last-login date, SAST time, and elapsed days. Reminders target active accounts with MBA or Ethics access. Reserved demo/example addresses are excluded from delivery. The admin button sends the current week's reminders; repeat clicks and scheduled runs use the same weekly reservation, so accounts already processed that week are skipped. Failed sends are eligible for retry. A reservation left unfinished by an interrupted process remains reserved for manual investigation; SMTP cannot guarantee exactly-once delivery across a crash.

Preview without sending:

```bash
flask --app run.py send-login-reminders
```

Send through the configured SMTP server:

```bash
flask --app run.py send-login-reminders --send
```

Set `PUBLIC_BASE_URL`, `MAIL_SERVER`, `MAIL_PORT`, `MAIL_DEFAULT_SENDER`, and the provider's TLS/SSL/authentication settings in the application's environment. Missing SMTP or public URL is reported as an unsuccessful send and does not mark a reminder delivered. The local demo deliberately disables SMTP, so it will not send reminders.

For the Ubuntu VPS, `deploy/ethics-login-reminders.service` and `.timer` provide a Monday 09:00 SAST schedule. Before installing them, update the service user, application paths, environment file, and interpreter path to match that VPS. Install under `/etc/systemd/system/`, then enable `ethics-login-reminders.timer`. These files are prepared only; the VPS timer has **not** been installed or activated from this workspace.

Both Flask applications use shared HTML error pages with proper HTTP status codes and a support reference. API errors use JSON. Error rendering does not query user profiles or dashboard data, so it still works during a database outage. 503 and 429 responses include `Retry-After`. Errors raised by an upstream proxy before Flask receives the request require that proxy's own error pages; Flask cannot render those.

Email delivery is best-effort: missing SMTP, connection/authentication failures, message-building errors, or a failed Ethics email worker are logged and reported as unavailable rather than crashing a saved workflow action. Existing bulk delivery reports retain delivered/failed recipient counts. SMTP delivery should be tested on the target VPS before enabling the timer.
