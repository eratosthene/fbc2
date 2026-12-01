"""add payment_method and a receipt's payment method, reference and fee

Revision ID: a1f6c3e8d207
Revises: b5e2c8a7d913
Create Date: 2026-12-01 00:00:00.000000

"""

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision = "a1f6c3e8d207"
down_revision = "b5e2c8a7d913"
branch_labels = None
depends_on = None


def upgrade():
    method = op.create_table(
        "payment_method",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("fee_percent", sa.Float(), server_default="0", nullable=False),
        sa.Column("fixed_fee", sa.Float(), server_default="0", nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )
    op.bulk_insert(
        method,
        [{"name": name} for name in ("Cash", "PayPal", "Venmo", "Cash App", "Zelle")],
    )
    with op.batch_alter_table("sales_receipt", schema=None) as batch_op:
        batch_op.add_column(sa.Column("payment_method_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("payment_reference", sa.String(length=100), nullable=True)
        )
        batch_op.add_column(
            sa.Column("payment_fee_override", sa.Float(), nullable=True)
        )
        batch_op.create_index(
            batch_op.f("ix_sales_receipt_payment_method_id"),
            ["payment_method_id"],
            unique=False,
        )
        batch_op.create_foreign_key(
            "fk_sales_receipt_payment_method_id",
            "payment_method",
            ["payment_method_id"],
            ["id"],
            ondelete="SET NULL",
        )


def downgrade():
    with op.batch_alter_table("sales_receipt", schema=None) as batch_op:
        batch_op.drop_constraint(
            "fk_sales_receipt_payment_method_id", type_="foreignkey"
        )
        batch_op.drop_index(batch_op.f("ix_sales_receipt_payment_method_id"))
        batch_op.drop_column("payment_fee_override")
        batch_op.drop_column("payment_reference")
        batch_op.drop_column("payment_method_id")
    op.drop_table("payment_method")
