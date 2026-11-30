import importlib.util
import os
import secrets
import sqlite3
import sys
from pathlib import Path

from jinja2 import FileSystemLoader
from sqlalchemy.engine import make_url
from config import Config


_MOUNTED_APP = None


def _resolve_sqlite_db_path(default_path: Path) -> Path:
    database_url = os.getenv("ETHICS_DATABASE_URL") or os.getenv("DATABASE_URL", "")
    if not database_url.startswith("sqlite:///"):
        return default_path

    # This is a SQLAlchemy URI, not an HTTP URL. A literal '#' is valid in
    # Windows sandbox directory names and must not be treated as a fragment.
    sqlite_path = make_url(database_url).database
    return Path(sqlite_path) if sqlite_path else default_path


def _ensure_sqlite_compatibility(db_path: Path):
    if not db_path.exists():
        return

    conn = sqlite3.connect(str(db_path))
    try:
        cur = conn.cursor()
        cur.execute("PRAGMA table_info(users)")
        existing_columns = {row[1] for row in cur.fetchall()}

        required_user_columns = {
            "staff_number": "ALTER TABLE users ADD COLUMN staff_number VARCHAR(255)",
            "specialisation": "ALTER TABLE users ADD COLUMN specialisation VARCHAR(255)",
            "authenticate_student": "ALTER TABLE users ADD COLUMN authenticate_student VARCHAR DEFAULT 'false'",
        }

        for column_name, ddl in required_user_columns.items():
            if column_name not in existing_columns:
                cur.execute(ddl)

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS archived_ethics_forms (
                archive_id VARCHAR(255) PRIMARY KEY,
                form_type VARCHAR(20) NOT NULL,
                original_form_id VARCHAR(255) NOT NULL,
                student_user_id VARCHAR(255) NOT NULL,
                student_name VARCHAR(255),
                student_email VARCHAR(255),
                original_created_at DATETIME,
                original_submitted_at DATETIME,
                archived_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                archived_by_user_id VARCHAR(255) NOT NULL,
                archive_reason TEXT,
                snapshot_json TEXT NOT NULL
            )
            """
        )
        for index_statement in (
            "CREATE INDEX IF NOT EXISTS ix_archived_ethics_forms_form_type ON archived_ethics_forms (form_type)",
            "CREATE INDEX IF NOT EXISTS ix_archived_ethics_forms_original_form_id ON archived_ethics_forms (original_form_id)",
            "CREATE INDEX IF NOT EXISTS ix_archived_ethics_forms_student_user_id ON archived_ethics_forms (student_user_id)",
            "CREATE INDEX IF NOT EXISTS ix_archived_ethics_forms_archived_at ON archived_ethics_forms (archived_at)",
        ):
            cur.execute(index_statement)

        conn.commit()
    finally:
        conn.close()


def get_mounted_app():
    global _MOUNTED_APP
    if _MOUNTED_APP is not None:
        return _MOUNTED_APP

    app_dir = Path(__file__).resolve().parent
    app_file = app_dir / "app.py"
    db_file = _resolve_sqlite_db_path(app_dir / "ethics.db")

    os.environ.setdefault("SECRET_KEY", Config.SECRET_KEY)
    os.environ.setdefault("ETHICS_DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    # The legacy Ethics module imports pandas. Keep its numerical runtime from
    # creating a large thread pool inside a constrained web worker.
    numeric_threads = os.getenv("ETHICS_NUMERIC_THREADS", "1")
    os.environ["OPENBLAS_NUM_THREADS"] = numeric_threads
    os.environ["OMP_NUM_THREADS"] = numeric_threads
    os.environ["MKL_NUM_THREADS"] = numeric_threads
    _ensure_sqlite_compatibility(db_file)

    if str(app_dir) not in sys.path:
        sys.path.insert(0, str(app_dir))
    project_root = app_dir.parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    spec = importlib.util.spec_from_file_location("ethics_production_runtime", app_file)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load production ethics app from {app_file}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.app.template_folder = str(app_dir / "templates")
    module.app.static_folder = str(app_dir / "static")
    module.app.jinja_loader = FileSystemLoader(str(app_dir / "templates"))
    _MOUNTED_APP = module.app
    return _MOUNTED_APP
