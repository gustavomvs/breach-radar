"""create breaches table

Revision ID: 0001
Revises:
Create Date: 2025-06-13 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "breaches",
        sa.Column("name", sa.String(length=255), primary_key=True),
        sa.Column("title", sa.String(length=255), nullable=True),
        sa.Column("domain", sa.String(length=255), nullable=True),
        sa.Column("breach_date", sa.Date(), nullable=True),
        sa.Column("added_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("modified_date", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pwn_count", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("data_classes", postgresql.JSONB(), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_sensitive", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_spam_list", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index("ix_breaches_domain", "breaches", ["domain"])
    op.create_index("ix_breaches_breach_date", "breaches", ["breach_date"])
    op.create_index("ix_breaches_added_date", "breaches", ["added_date"])
    op.create_index("ix_breaches_is_verified", "breaches", ["is_verified"])


def downgrade() -> None:
    op.drop_index("ix_breaches_is_verified", table_name="breaches")
    op.drop_index("ix_breaches_added_date", table_name="breaches")
    op.drop_index("ix_breaches_breach_date", table_name="breaches")
    op.drop_index("ix_breaches_domain", table_name="breaches")
    op.drop_table("breaches")
