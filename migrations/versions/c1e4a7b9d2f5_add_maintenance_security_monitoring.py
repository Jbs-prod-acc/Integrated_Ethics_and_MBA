"""Add restricted MBA maintenance role and security audit events.

Revision ID: c1e4a7b9d2f5
Revises: b7d3f1a9c5e2
Create Date: 2026-11-30 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "c1e4a7b9d2f5"
down_revision = "b7d3f1a9c5e2"
branch_labels = None
depends_on = None


ROLE_CHECK = (
    "mba_role is null or mba_role in "
    "('main_admin','admin','scholar','student','examiner','hdc','maintenance')"
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "users" in tables:
        constraints = {item.get("name") for item in inspector.get_check_constraints("users")}
        with op.batch_alter_table("users") as batch:
            if "mba_user_role_check" in constraints:
                batch.drop_constraint("mba_user_role_check", type_="check")
            batch.create_check_constraint("mba_user_role_check", ROLE_CHECK)

    if "mba_security_events" not in tables:
        op.create_table(
            "mba_security_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("occurred_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
            sa.Column("event_type", sa.String(length=80), nullable=False),
            sa.Column("severity", sa.String(length=20), nullable=False, server_default="info"),
            sa.Column("user_email", sa.String(length=255), nullable=True),
            sa.Column("method", sa.String(length=12), nullable=True),
            sa.Column("path", sa.String(length=500), nullable=True),
            sa.Column("status_code", sa.Integer(), nullable=True),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("user_agent", sa.String(length=255), nullable=True),
            sa.Column("message", sa.String(length=500), nullable=False),
            sa.Column("details", sa.Text(), nullable=True),
        )
        for column in ("occurred_at", "event_type", "severity", "user_email", "status_code"):
            op.create_index(f"ix_mba_security_events_{column}", "mba_security_events", [column])


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "mba_security_events" in tables:
        op.drop_table("mba_security_events")
    if "users" in tables:
        constraints = {item.get("name") for item in inspector.get_check_constraints("users")}
        with op.batch_alter_table("users") as batch:
            if "mba_user_role_check" in constraints:
                batch.drop_constraint("mba_user_role_check", type_="check")
            batch.create_check_constraint(
                "mba_user_role_check",
                "mba_role is null or mba_role in ('main_admin','admin','scholar','student','examiner','hdc')",
            )
