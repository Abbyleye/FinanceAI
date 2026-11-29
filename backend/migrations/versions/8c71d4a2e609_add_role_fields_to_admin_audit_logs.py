"""add role fields to admin audit logs"""

from alembic import op
import sqlalchemy as sa


revision = "8c71d4a2e609"
down_revision = "35a25607c1b1"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "admin_audit_logs",
        sa.Column("previous_role", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "admin_audit_logs",
        sa.Column("new_role", sa.String(length=20), nullable=True),
    )


def downgrade():
    op.drop_column("admin_audit_logs", "new_role")
    op.drop_column("admin_audit_logs", "previous_role")
