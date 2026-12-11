"""Expand demo zones to include the college near Kegaon."""

import sqlalchemy as sa

from alembic import op

revision = "b913expand_zones"
down_revision = "a812central_admin"
branch_labels = None
depends_on = None


def set_bounds(west, east, south, north):
    connection = op.get_bind()
    for name, bounds in {
        "Zone A": (west, 17.66, 75.91, north),
        "Zone B": (75.91, 17.66, east, north),
        "Zone C": (west, south, 75.91, 17.66),
        "Zone D": (75.91, south, east, 17.66),
    }.items():
        connection.execute(sa.text(
            "UPDATE zone SET boundary = ST_MakeEnvelope(:w, :s, :e, :n, 4326) "
            "WHERE name = :name"
        ), dict(name=name, w=bounds[0], s=bounds[1], e=bounds[2], n=bounds[3]))


def upgrade():
    set_bounds(75.85, 75.97, 17.62, 17.715)
    # Existing out-of-zone reports become visible in their newly covered zone.
    op.execute(sa.text(
        "UPDATE complaint c SET zone_id = ("
        "SELECT z.id FROM zone z WHERE ST_Covers(z.boundary, "
        "ST_SetSRID(ST_MakePoint(c.longitude, c.latitude), 4326)) "
        "ORDER BY z.id LIMIT 1) WHERE c.zone_id IS NULL"
    ))


def downgrade():
    set_bounds(75.85, 75.97, 17.62, 17.70)
    op.execute(sa.text(
        "UPDATE complaint c SET zone_id = NULL FROM zone z "
        "WHERE c.zone_id = z.id AND NOT ST_Covers(z.boundary, "
        "ST_SetSRID(ST_MakePoint(c.longitude, c.latitude), 4326))"
    ))
