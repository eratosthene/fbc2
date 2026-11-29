"""add unit_artist

Revision ID: a4d7e1c9b602
Revises: c3e8a1d95f42
Create Date: 2026-11-28 12:00:00.000000

Only the table, for the Artists of each Unit (#263). It adds, and drops
nothing. Both columns are Integers, as unit.id and artist.artist_id are, so
MariaDB accepts the foreign keys. Run `flask backfill-unit-artists` after it
to fill the table for Units that are already sold.
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "a4d7e1c9b602"
down_revision = "c3e8a1d95f42"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "unit_artist",
        sa.Column("unit_id", sa.Integer(), nullable=False),
        sa.Column("artist_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["artist_id"], ["artist.artist_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["unit_id"], ["unit.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("unit_id", "artist_id"),
    )


def downgrade():
    op.drop_table("unit_artist")
