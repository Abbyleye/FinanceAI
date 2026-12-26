"""add expense source key"""

from alembic import op
import sqlalchemy as sa


revision = "f1c84e7a2d60"
down_revision = "e6a9c3d18b52"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "expenses",
        sa.Column("source_key", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "ux_expenses_user_source",
        "expenses",
        ["user_id", "source_key"],
        unique=True,
    )


def downgrade():
    op.drop_index("ux_expenses_user_source", table_name="expenses")
    op.drop_column("expenses", "source_key")
