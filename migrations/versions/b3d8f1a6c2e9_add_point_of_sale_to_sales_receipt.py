"""add event, sales tax and the page's sale ID to sales_receipt

Revision ID: b3d8f1a6c2e9
Revises: a1f6c3e8d207
Create Date: 2026-12-01 00:00:00.000000

"""

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision = "b3d8f1a6c2e9"
down_revision = "a1f6c3e8d207"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("sales_receipt", schema=None) as batch_op:
        batch_op.add_column(sa.Column("event_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("sales_tax", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("sale_id", sa.String(length=36), nullable=True))
        batch_op.create_index(
            batch_op.f("ix_sales_receipt_event_id"), ["event_id"], unique=False
        )
        batch_op.create_unique_constraint("uq_sales_receipt_sale_id", ["sale_id"])
        batch_op.create_foreign_key(
            "fk_sales_receipt_event_id",
            "event",
            ["event_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade():
    with op.batch_alter_table("sales_receipt", schema=None) as batch_op:
        batch_op.drop_constraint("fk_sales_receipt_event_id", type_="foreignkey")
        batch_op.drop_constraint("uq_sales_receipt_sale_id", type_="unique")
        batch_op.drop_index(batch_op.f("ix_sales_receipt_event_id"))
        batch_op.drop_column("sale_id")
        batch_op.drop_column("sales_tax")
        batch_op.drop_column("event_id")
