"""Add a small optional worker profile thumbnail."""

import sqlalchemy as sa

from alembic import op

revision = "c012_worker_avatar"
down_revision = "b913expand_zones"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("worker", sa.Column("avatar", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column("worker", "avatar")
