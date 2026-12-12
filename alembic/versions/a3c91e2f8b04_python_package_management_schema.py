"""python_package_management_schema

Revision ID: a3c91e2f8b04
Revises: 62b4c59ecde1
Create Date: 2026-12-11 23:55:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a3c91e2f8b04"
down_revision: Union[str, Sequence[str], None] = "62b4c59ecde1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "runtime_environments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("profile", sa.String(length=64), nullable=False),
        sa.Column("python_version", sa.String(length=32), nullable=False),
        sa.Column("judge0_language_id", sa.Integer(), nullable=True),
        sa.Column("execution_enabled", sa.Boolean(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("preinstalled_packages", sa.JSON(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_runtime_environments_slug"), "runtime_environments", ["slug"], unique=True)

    op.create_table(
        "packages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("normalized_name", sa.String(length=120), nullable=False),
        sa.Column("summary", sa.String(length=512), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("home_page", sa.String(length=512), nullable=True),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("pypi_project_url", sa.String(length=512), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_packages_approval_status"), "packages", ["approval_status"], unique=False)
    op.create_index(op.f("ix_packages_name"), "packages", ["name"], unique=True)
    op.create_index(op.f("ix_packages_normalized_name"), "packages", ["normalized_name"], unique=True)

    op.create_table(
        "package_versions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("package_id", sa.Integer(), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("requires_python", sa.String(length=120), nullable=True),
        sa.Column("approval_status", sa.String(length=32), nullable=False),
        sa.Column("is_yanked", sa.Boolean(), nullable=False),
        sa.Column("wheel_filename", sa.String(length=255), nullable=True),
        sa.Column("wheel_sha256", sa.String(length=64), nullable=True),
        sa.Column("wheel_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("dependencies_json", sa.JSON(), nullable=True),
        sa.Column("os_compatibility", sa.String(length=120), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["package_id"], ["packages.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("package_id", "version", name="uq_package_versions_package_version"),
    )
    op.create_index(op.f("ix_package_versions_approval_status"), "package_versions", ["approval_status"], unique=False)
    op.create_index(op.f("ix_package_versions_package_id"), "package_versions", ["package_id"], unique=False)

    op.create_table(
        "python_projects",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("owner_user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("slug", sa.String(length=140), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("runtime_environment_id", sa.Integer(), nullable=True),
        sa.Column("python_version", sa.String(length=32), nullable=False),
        sa.Column("judge0_language_id", sa.Integer(), nullable=False),
        sa.Column("source_code", sa.Text(), nullable=True),
        sa.Column("lockfile_json", sa.JSON(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["runtime_environment_id"], ["runtime_environments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("owner_user_id", "slug", name="uq_python_projects_owner_slug"),
    )
    op.create_index(op.f("ix_python_projects_owner_user_id"), "python_projects", ["owner_user_id"], unique=False)
    op.create_index(op.f("ix_python_projects_runtime_environment_id"), "python_projects", ["runtime_environment_id"], unique=False)
    op.create_index(op.f("ix_python_projects_slug"), "python_projects", ["slug"], unique=False)

    op.create_table(
        "package_cache_metadata",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("package_version_id", sa.Integer(), nullable=False),
        sa.Column("cache_key", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("storage_path", sa.String(length=512), nullable=True),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column("last_accessed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["package_version_id"], ["package_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("package_version_id", name="uq_package_cache_version"),
        sa.UniqueConstraint("cache_key"),
    )
    op.create_index(op.f("ix_package_cache_metadata_package_version_id"), "package_cache_metadata", ["package_version_id"], unique=False)

    op.create_table(
        "package_install_jobs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("requested_by_user_id", sa.Integer(), nullable=False),
        sa.Column("package_id", sa.Integer(), nullable=True),
        sa.Column("package_version_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.Column("runtime_ready", sa.Boolean(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["package_id"], ["packages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["package_version_id"], ["package_versions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["python_projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_package_install_jobs_package_id"), "package_install_jobs", ["package_id"], unique=False)
    op.create_index(op.f("ix_package_install_jobs_project_id"), "package_install_jobs", ["project_id"], unique=False)
    op.create_index(op.f("ix_package_install_jobs_requested_by_user_id"), "package_install_jobs", ["requested_by_user_id"], unique=False)
    op.create_index(op.f("ix_package_install_jobs_status"), "package_install_jobs", ["status"], unique=False)

    op.create_table(
        "project_dependencies",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("package_id", sa.Integer(), nullable=False),
        sa.Column("package_version_id", sa.Integer(), nullable=False),
        sa.Column("requested_version", sa.String(length=64), nullable=False),
        sa.Column("locked_version", sa.String(length=64), nullable=False),
        sa.Column("runtime_ready", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["package_id"], ["packages.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["package_version_id"], ["package_versions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["python_projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "package_id", name="uq_project_dependencies_project_package"),
    )
    op.create_index(op.f("ix_project_dependencies_package_id"), "project_dependencies", ["package_id"], unique=False)
    op.create_index(op.f("ix_project_dependencies_package_version_id"), "project_dependencies", ["package_version_id"], unique=False)
    op.create_index(op.f("ix_project_dependencies_project_id"), "project_dependencies", ["project_id"], unique=False)


def downgrade() -> None:
    op.drop_table("project_dependencies")
    op.drop_table("package_install_jobs")
    op.drop_table("package_cache_metadata")
    op.drop_table("python_projects")
    op.drop_table("package_versions")
    op.drop_table("packages")
    op.drop_table("runtime_environments")
