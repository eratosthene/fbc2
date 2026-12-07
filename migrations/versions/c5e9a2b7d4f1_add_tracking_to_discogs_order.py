"""add shipping carrier, tracking number and tracking url to discogs_order

Revision ID: c5e9a2b7d4f1
Revises: b3d8f1a6c2e9
Create Date: 2026-12-06 00:00:00.000000

"""

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision = "c5e9a2b7d4f1"
down_revision = "b3d8f1a6c2e9"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("discogs_order", schema=None) as batch_op:
        batch_op.add_column(sa.Column("shipping_carrier", sa.String(length=40)))
        batch_op.add_column(sa.Column("tracking_number", sa.String(length=40)))
        batch_op.add_column(sa.Column("tracking_url", sa.String(length=255)))


def downgrade():
    with op.batch_alter_table("discogs_order", schema=None) as batch_op:
        batch_op.drop_column("tracking_url")
        batch_op.drop_column("tracking_number")
        batch_op.drop_column("shipping_carrier")
