"""embed_configurations

Revision ID: c5e93f2b0d11
Revises: b4d82e1a9c10
Create Date: 2026-12-22 04:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c5e93f2b0d11"
down_revision: Union[str, Sequence[str], None] = "b4d82e1a9c10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "embed_configurations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("public_id", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("title", sa.String(length=160), nullable=False, server_default="Code Editor"),
        sa.Column("theme", sa.String(length=20), nullable=False, server_default="dark"),
        sa.Column("accent_color", sa.String(length=20), nullable=False, server_default="#3b82f6"),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column("default_language_id", sa.Integer(), nullable=False, server_default="71"),
        sa.Column("default_runtime_id", sa.String(length=64), nullable=True),
        sa.Column("default_source_code", sa.Text(), nullable=False),
        sa.Column("allowed_language_ids", sa.JSON(), nullable=True),
        sa.Column("session_ttl_seconds", sa.Integer(), nullable=False, server_default="900"),
        sa.Column("enable_stdin", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("enable_output", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("enable_packages", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("enable_intellisense", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("enable_branding", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("read_only", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("show_run_button", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("editor_height_px", sa.Integer(), nullable=False, server_default="420"),
        sa.Column("font_size", sa.Integer(), nullable=False, server_default="14"),
        sa.Column("daily_execution_limit", sa.Integer(), nullable=True),
        sa.Column("created_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("public_id"),
    )
    op.create_index("ix_embed_configurations_client_id", "embed_configurations", ["client_id"])
    op.create_index("ix_embed_configurations_public_id", "embed_configurations", ["public_id"])

    op.create_table(
        "embed_allowed_origins",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("configuration_id", sa.Integer(), nullable=False),
        sa.Column("origin", sa.String(length=300), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("is_localhost", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["configuration_id"], ["embed_configurations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("configuration_id", "origin", name="uq_embed_origin_config"),
    )
    op.create_index(
        "ix_embed_allowed_origins_configuration_id",
        "embed_allowed_origins",
        ["configuration_id"],
    )

    op.create_table(
        "embed_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("configuration_id", sa.Integer(), nullable=False),
        sa.Column("client_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("token_prefix", sa.String(length=20), nullable=False),
        sa.Column("authorized_origin", sa.String(length=300), nullable=False),
        sa.Column("external_user_id", sa.String(length=120), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("last_seen_at", sa.DateTime(), nullable=True),
        sa.Column("permissions", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["client_id"], ["clients.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["configuration_id"], ["embed_configurations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_embed_sessions_client_id", "embed_sessions", ["client_id"])
    op.create_index("ix_embed_sessions_configuration_id", "embed_sessions", ["configuration_id"])
    op.create_index("ix_embed_sessions_token_prefix", "embed_sessions", ["token_prefix"])


def downgrade() -> None:
    op.drop_table("embed_sessions")
    op.drop_table("embed_allowed_origins")
    op.drop_table("embed_configurations")
