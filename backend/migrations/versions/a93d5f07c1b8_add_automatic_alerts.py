"""add automatic alerts"""

from alembic import op
import sqlalchemy as sa


revision = "a93d5f07c1b8"
down_revision = "f1c84e7a2d60"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "alert_connections",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("last_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_result", sa.String(length=20), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id"),
    )
    op.create_index(
        "ix_alert_connections_key_hash", "alert_connections", ["key_hash"], unique=True
    )
    op.create_table(
        "pending_alerts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("app_name", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("is_certain", sa.Boolean(), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_pending_alerts_user_id", "pending_alerts", ["user_id"])


def downgrade():
    op.drop_index("ix_pending_alerts_user_id", table_name="pending_alerts")
    op.drop_table("pending_alerts")
    op.drop_index("ix_alert_connections_key_hash", table_name="alert_connections")
    op.drop_table("alert_connections")
