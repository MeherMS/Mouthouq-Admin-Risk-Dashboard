"""make warning_outcome.actor_acted nullable (NULL = not measured)

Revision ID: c2d8a5f0e913
Revises: b7e3d19c4f2a
Create Date: 2026-12-02 10:00:00

"""
from alembic import op
import sqlalchemy as sa


revision = "c2d8a5f0e913"
down_revision = "b7e3d19c4f2a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("warning_outcome") as batch:
        batch.alter_column(
            "actor_acted",
            existing_type=sa.Boolean(),
            nullable=True,
        )


def downgrade() -> None:
    # NULL has no meaning in the old schema, so map it to False first.
    op.execute("UPDATE warning_outcome SET actor_acted = 0 WHERE actor_acted IS NULL")
    with op.batch_alter_table("warning_outcome") as batch:
        batch.alter_column(
            "actor_acted",
            existing_type=sa.Boolean(),
            nullable=False,
        )