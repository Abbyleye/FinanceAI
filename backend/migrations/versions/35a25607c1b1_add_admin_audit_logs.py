"""add admin audit logs"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "35a25607c1b1"
down_revision = "caf9fdc67f33"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = inspect(bind)

    if not inspector.has_table("admin_audit_logs"):
        op.create_table(
            "admin_audit_logs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("actor_user_id", sa.Integer(), nullable=False),
            sa.Column("target_user_id", sa.Integer(), nullable=False),
            sa.Column("action", sa.String(length=20), nullable=False),
            sa.Column("previous_is_active", sa.Boolean(), nullable=False),
            sa.Column("new_is_active", sa.Boolean(), nullable=False),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"]),
            sa.ForeignKeyConstraint(["target_user_id"], ["users.id"]),
            sa.PrimaryKeyConstraint("id"),
        )

    inspector = inspect(bind)
    existing_indexes = {
        index["name"]
        for index in inspector.get_indexes("admin_audit_logs")
    }

    indexes = {
        "ix_admin_audit_logs_id": "id",
        "ix_admin_audit_logs_actor_user_id": "actor_user_id",
        "ix_admin_audit_logs_target_user_id": "target_user_id",
    }

    for index_name, column_name in indexes.items():
        if index_name not in existing_indexes:
            op.create_index(
                index_name,
                "admin_audit_logs",
                [column_name],
                unique=False,
            )


def downgrade():
    bind = op.get_bind()
    inspector = inspect(bind)

    if inspector.has_table("admin_audit_logs"):
        existing_indexes = {
            index["name"]
            for index in inspector.get_indexes("admin_audit_logs")
        }

        for index_name in (
            "ix_admin_audit_logs_target_user_id",
            "ix_admin_audit_logs_actor_user_id",
            "ix_admin_audit_logs_id",
        ):
            if index_name in existing_indexes:
                op.drop_index(
                    index_name,
                    table_name="admin_audit_logs",
                )

        op.drop_table("admin_audit_logs")
