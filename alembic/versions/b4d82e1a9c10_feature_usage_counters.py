"""feature_usage_counters

Revision ID: b4d82e1a9c10
Revises: a3c91e2f8b04
Create Date: 2026-12-12 02:50:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b4d82e1a9c10"
down_revision: Union[str, Sequence[str], None] = "a3c91e2f8b04"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "api_usage",
        sa.Column("intellisense_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "api_usage",
        sa.Column("package_ops_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "api_usage",
        sa.Column("lsp_session_count", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("api_usage", "lsp_session_count")
    op.drop_column("api_usage", "package_ops_count")
    op.drop_column("api_usage", "intellisense_count")
