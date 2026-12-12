"""Python package catalogue, projects, dependencies and install jobs."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, List, Optional

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utcnow

if TYPE_CHECKING:
    from app.db.models.user import User


class InstallJobStatus(str, Enum):
    queued = "queued"
    validating = "validating"
    succeeded = "succeeded"
    failed = "failed"
    conflict = "conflict"
    blocked = "blocked"
    timeout = "timeout"


class PackageApprovalStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    blocked = "blocked"


class RuntimeProfile(str, Enum):
    standard = "standard"
    python_with_libs = "python_with_libs"


class RuntimeEnvironment(TimestampMixin, Base):
    """Known Python execution profiles."""

    __tablename__ = "runtime_environments"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    profile: Mapped[str] = mapped_column(String(64), nullable=False, default=RuntimeProfile.standard.value)
    python_version: Mapped[str] = mapped_column(String(32), nullable=False)
    judge0_language_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    execution_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    preinstalled_packages: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class Package(TimestampMixin, Base):
    """Approved / pending package catalogue entry."""

    __tablename__ = "packages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    normalized_name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    summary: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    home_page: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PackageApprovalStatus.pending.value,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    pypi_project_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    versions: Mapped[List["PackageVersion"]] = relationship(
        back_populates="package",
        cascade="all, delete-orphan",
    )


class PackageVersion(TimestampMixin, Base):
    __tablename__ = "package_versions"
    __table_args__ = (
        UniqueConstraint("package_id", "version", name="uq_package_versions_package_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    package_id: Mapped[int] = mapped_column(
        ForeignKey("packages.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    requires_python: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    approval_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=PackageApprovalStatus.pending.value,
        index=True,
    )
    is_yanked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    wheel_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    wheel_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    wheel_size_bytes: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    dependencies_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    os_compatibility: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    package: Mapped["Package"] = relationship(back_populates="versions")


class PythonProject(TimestampMixin, Base):
    """Developer-owned Python project with a dependency manifest."""

    __tablename__ = "python_projects"
    __table_args__ = (
        UniqueConstraint("owner_user_id", "slug", name="uq_python_projects_owner_slug"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    owner_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(String(140), nullable=False, index=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    runtime_environment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("runtime_environments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    python_version: Mapped[str] = mapped_column(String(32), nullable=False, default="3.8.1")
    judge0_language_id: Mapped[int] = mapped_column(Integer, nullable=False, default=71)
    source_code: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    lockfile_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    owner: Mapped["User"] = relationship()
    runtime: Mapped[Optional["RuntimeEnvironment"]] = relationship()
    dependencies: Mapped[List["ProjectDependency"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )
    install_jobs: Mapped[List["PackageInstallJob"]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
    )


class ProjectDependency(TimestampMixin, Base):
    __tablename__ = "project_dependencies"
    __table_args__ = (
        UniqueConstraint("project_id", "package_id", name="uq_project_dependencies_project_package"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("python_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    package_id: Mapped[int] = mapped_column(
        ForeignKey("packages.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    package_version_id: Mapped[int] = mapped_column(
        ForeignKey("package_versions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    requested_version: Mapped[str] = mapped_column(String(64), nullable=False)
    locked_version: Mapped[str] = mapped_column(String(64), nullable=False)
    runtime_ready: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="locked")

    project: Mapped["PythonProject"] = relationship(back_populates="dependencies")
    package: Mapped["Package"] = relationship()
    package_version: Mapped["PackageVersion"] = relationship()


class PackageInstallJob(TimestampMixin, Base):
    __tablename__ = "package_install_jobs"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("python_projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    requested_by_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    package_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("packages.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    package_version_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("package_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(32), nullable=False, default="install")
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=InstallJobStatus.queued.value,
        index=True,
    )
    message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    details: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    runtime_ready: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    project: Mapped["PythonProject"] = relationship(back_populates="install_jobs")


class PackageCacheMetadata(TimestampMixin, Base):
    __tablename__ = "package_cache_metadata"
    __table_args__ = (
        UniqueConstraint("package_version_id", name="uq_package_cache_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    package_version_id: Mapped[int] = mapped_column(
        ForeignKey("package_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    cache_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    storage_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_accessed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True, default=utcnow)
