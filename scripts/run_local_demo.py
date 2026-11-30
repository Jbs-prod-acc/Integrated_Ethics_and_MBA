"""Start the local acceptance workspace without changing the deployment .env."""

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import secrets
import sys


ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5003)
    parser.add_argument(
        "--reset-demo", action="store_true",
        help="Restore the dummy accounts and stage fixtures to their starting states.",
    )
    parser.add_argument("--seed-only", action="store_true", help="Prepare the demo and exit.")
    args = parser.parse_args()

    instance = ROOT / "instance"
    instance.mkdir(exist_ok=True)
    database = instance / "workflow-demo.db"
    if args.reset_demo and database.exists():
        # A fresh database also removes later-stage evidence left by testing.
        # Retain the old demo so resetting never destroys the user's test work.
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S-%f")
        backup = instance / f"workflow-demo-backup-{stamp}.db"
        database.rename(backup)
        print(f"Previous demo retained as {backup.name}", flush=True)
    needs_seed = not database.exists() or args.reset_demo
    secret_file = instance / "workflow-demo.secret"
    if not secret_file.exists():
        secret_file.write_text(secrets.token_urlsafe(48), encoding="utf-8")
    database_uri = f"sqlite:///{database.as_posix()}"
    # Set these before any app import: the legacy ORM configures its engine at
    # import time. Empty mail settings also prevent .env SMTP values being loaded.
    os.environ.update({
        "DATABASE_URL": database_uri,
        "ETHICS_DATABASE_URL": database_uri,
        "SECRET_KEY": secret_file.read_text(encoding="utf-8").strip(),
        "FLASK_ENV": "development",
        "FLASK_DEBUG": "false",
        "APP_ENV": "local",
        "SESSION_COOKIE_SECURE": "false",
        "WTF_CSRF_ENABLED": "true",
        "PUBLIC_BASE_URL": f"http://127.0.0.1:{args.port}",
        "PREFERRED_URL_SCHEME": "http",
        "MAIL_SERVER": "",
        "MAIL_USERNAME": "",
        "MAIL_PASSWORD": "",
        "EMAIL": "",
        "EMAIL_CODE": "",
        "MICROSOFT_CLIENT_ID": "",
        "MICROSOFT_CLIENT_SECRET": "",
        "ETHICS_NUMERIC_THREADS": "1",
    })
    sys.path.insert(0, str(ROOT))
    from app import create_app
    from app.extensions import db
    from app.models import MbaUser
    from app.workflow_demo import DEFAULT_WORKFLOW_PASSWORD, seed_workflow_demo

    app = create_app()
    if not needs_seed:
        with app.app_context():
            # Recover an interrupted first seed, or upgrade an older demo that
            # predates the separate stage accounts.
            needs_seed = MbaUser.query.filter_by(email="student.completed@demo.test").first() is None
            db.session.remove()
    if needs_seed:
        with app.app_context():
            result = seed_workflow_demo(os.getenv("WORKFLOW_DEMO_PASSWORD") or DEFAULT_WORKFLOW_PASSWORD)
        print(f"Prepared {len(result['accounts'])} local dummy accounts.", flush=True)
    print(f"Demo login: http://127.0.0.1:{args.port}/login", flush=True)
    print("Account guide: docs/DEMO_TESTING_GUIDE.md", flush=True)
    if not args.seed_only:
        app.run(host="127.0.0.1", port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
