"""drop unit.grading and unit.description

Revision ID: b5e2c8a7d913
Revises: a4d7e1c9b602
Create Date: 2026-11-29 12:00:00.000000

Drops the Unit's old combined grade and its free-text description (#269).
Grades and notes have had their own columns since #236, and nothing reads
either column now. THIS DROPS DATA: take a backup first. The downgrade only
puts the empty columns back.
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "b5e2c8a7d913"
down_revision = "a4d7e1c9b602"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("unit") as batch_op:
        batch_op.drop_column("description")
        batch_op.drop_column("grading")


def downgrade():
    with op.batch_alter_table("unit") as batch_op:
        batch_op.add_column(sa.Column("grading", sa.String(length=20), nullable=True))
        batch_op.add_column(
            sa.Column("description", sa.String(length=300), nullable=True)
        )
