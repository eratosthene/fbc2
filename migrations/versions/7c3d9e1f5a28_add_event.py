"""add event table and expense.event_id, expense.event_fee

Revision ID: 7c3d9e1f5a28
Revises: b5e2c8a7d913
Create Date: 2026-12-01 00:00:00.000000

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "7c3d9e1f5a28"
down_revision = "b5e2c8a7d913"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "event",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("entry_fee", sa.Float(), nullable=True),
        sa.Column("sales_tax_rate", sa.Float(), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("event", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_event_start_date"), ["start_date"], unique=False
        )
    with op.batch_alter_table("expense", schema=None) as batch_op:
        batch_op.add_column(sa.Column("event_id", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column(
                "event_fee", sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )
        batch_op.create_index(batch_op.f("ix_expense_event_id"), ["event_id"])
        batch_op.create_foreign_key(
            "fk_expense_event_id", "event", ["event_id"], ["id"], ondelete="SET NULL"
        )
    with op.batch_alter_table("expense", schema=None) as batch_op:
        # The model has no database default; the column needed one to add.
        batch_op.alter_column(
            "event_fee",
            existing_type=sa.Boolean(),
            existing_nullable=False,
            server_default=None,
        )


def downgrade():
    with op.batch_alter_table("expense", schema=None) as batch_op:
        batch_op.drop_constraint("fk_expense_event_id", type_="foreignkey")
        batch_op.drop_index(batch_op.f("ix_expense_event_id"))
        batch_op.drop_column("event_fee")
        batch_op.drop_column("event_id")
    op.drop_table("event")
