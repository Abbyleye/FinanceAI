"""add user finances"""

from alembic import op
import sqlalchemy as sa


revision = "e6a9c3d18b52"
down_revision = "d4f7b2c91e35"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "user_finances",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("monthly_budget", sa.Float(), nullable=True),
        sa.Column("available_balance", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("user_id"),
    )


def downgrade():
    op.drop_table("user_finances")
