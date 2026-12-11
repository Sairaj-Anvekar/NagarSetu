"""Add an explicit central administrator role scope."""
import sqlalchemy as sa

from alembic import op

revision = "a812central_admin"
down_revision = "72b37fe9cd71"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("admin", sa.Column("is_central", sa.Boolean(), nullable=False,
                                    server_default=sa.false()))


def downgrade():
    op.drop_column("admin", "is_central")
