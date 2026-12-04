"""add synthetic_profile to stores (synthetic ground truth)

Revision ID: b7e3d19c4f2a
Revises: 9a4c2e1b7d10
Create Date: 2026-12-01 10:00:00

"""
from alembic import op
import sqlalchemy as sa


revision = "b7e3d19c4f2a"
down_revision = "9a4c2e1b7d10"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("stores") as batch:
        batch.add_column(sa.Column("synthetic_profile", sa.String(32), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("stores") as batch:
        batch.drop_column("synthetic_profile")