"""Authoritative Python runtime registry.

All execution, analysis, Package Manager, and IntelliSense code must read
Python version, approved pins, interpreters, and extraPaths from here.
API ids are python-standard / python-enhanced. Legacy DB slug
python-with-libs is an alias, not a second runtime.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

# --- pinned Enhanced set (must match enhanced-python-executor/requirements-runtime.txt) ---

ENHANCED_PYTHON_VERSION = "3.11.11"
STANDARD_PYTHON_VERSION = "3.8.1"

RUNTIME_PYTHON_STANDARD = "python-standard"
RUNTIME_PYTHON_ENHANCED = "python-enhanced"

APPROVED_EXECUTION_PACKAGES: dict[str, str] = {
    "numpy": "1.24.4",
    "pandas": "2.0.3",
    "scipy": "1.10.1",
    "matplotlib": "3.7.5",
    "scikit-learn": "1.3.2",
    "seaborn": "0.13.2",
    "sympy": "1.12",
    "biopython": "1.83",
    "pillow": "10.2.0",
    "requests": "2.31.0",
}

# Distribution name (PEP 503 / PyPI) → import / filesystem name used by Pyright.
DISTRIBUTION_IMPORT_NAMES: dict[str, str] = {
    "scikit-learn": "sklearn",
    "pillow": "PIL",
    "biopython": "Bio",
}

# Import / common alias → distribution name for catalogue lookup.
IMPORT_TO_DISTRIBUTION: dict[str, str] = {
    "sklearn": "scikit-learn",
    "pil": "pillow",
    "pillow": "pillow",
    "bio": "biopython",
}


def normalize_distribution_name(name: str) -> str:
    """PEP 503-ish normalize, then map import aliases to distribution names."""
    import re

    key = re.sub(r"[-_.]+", "-", (name or "").strip().lower())
    return IMPORT_TO_DISTRIBUTION.get(key, key)


def import_name_for_distribution(distribution: str) -> str:
    key = normalize_distribution_name(distribution)
    return DISTRIBUTION_IMPORT_NAMES.get(key, key.replace("-", "_"))


def filesystem_folder_for_distribution(distribution: str) -> str:
    """Top-level site-packages folder used for health probes."""
    key = normalize_distribution_name(distribution)
    return DISTRIBUTION_IMPORT_NAMES.get(key, key.replace("-", "_"))

# POSIX paths as served to Pyright/Linux containers. Do not stringify Path("/")
# on Windows — that becomes "\\opt\\..." and breaks extraPaths assertions/config.
ANALYSIS_RUNTIME_ROOT_POSIX = "/opt/analysis-runtime"
ANALYSIS_SITE_PACKAGES_POSIX = (
    "/opt/analysis-runtime/lib/python3.11/site-packages"
)
ANALYSIS_PYTHON_POSIX = "/opt/analysis-runtime/bin/python"
EXECUTION_RUNTIME_ROOT_POSIX = "/opt/runtime"
EXECUTION_PYTHON_POSIX = "/opt/runtime/bin/python"

ANALYSIS_RUNTIME_ROOT = Path(ANALYSIS_RUNTIME_ROOT_POSIX)
ANALYSIS_SITE_PACKAGES = Path(ANALYSIS_SITE_PACKAGES_POSIX)
ANALYSIS_PYTHON = Path(ANALYSIS_PYTHON_POSIX)
EXECUTION_RUNTIME_ROOT = Path(EXECUTION_RUNTIME_ROOT_POSIX)
EXECUTION_PYTHON = Path(EXECUTION_PYTHON_POSIX)

# DB RuntimeEnvironment.slug values (legacy; not API ids)
DB_SLUG_STANDARD = "judge0-python-3.8.1-standard"
DB_SLUG_ENHANCED = "python-with-libs"

_ALIASES: dict[str, str] = {
    "standard": RUNTIME_PYTHON_STANDARD,
    "python": RUNTIME_PYTHON_STANDARD,
    "python-standard": RUNTIME_PYTHON_STANDARD,
    "judge0": RUNTIME_PYTHON_STANDARD,
    DB_SLUG_STANDARD: RUNTIME_PYTHON_STANDARD,
    "enhanced": RUNTIME_PYTHON_ENHANCED,
    "python-enhanced": RUNTIME_PYTHON_ENHANCED,
    "python-with-libs": RUNTIME_PYTHON_ENHANCED,
    "with-libs": RUNTIME_PYTHON_ENHANCED,
    DB_SLUG_ENHANCED: RUNTIME_PYTHON_ENHANCED,
}


@dataclass(frozen=True)
class AnalysisEnvironment:
    """Pyright / IntelliSense environment (never executes user code)."""

    root: str
    python: str
    site_packages: str
    extra_paths: tuple[str, ...]
    isolated_from_fastapi: bool = True
    executes_user_code: bool = False


@dataclass(frozen=True)
class ExecutionEnvironment:
    """Where user code runs."""

    kind: str  # judge0 | enhanced-executor
    python: str | None
    root: str | None
    language_id: int | None
    public_untrusted_enabled: bool = False


@dataclass(frozen=True)
class RuntimeCapabilities:
    supports_packages: bool
    supports_intellisense_third_party: bool
    cpu_time_limit_seconds: int
    wall_time_limit_seconds: int
    memory_limit_kb: int
    max_processes: int
    max_output_bytes: int


@dataclass(frozen=True)
class RuntimeSpec:
    id: str
    name: str
    description: str
    python_version: str
    db_slug: str
    db_profile: str
    packages: Mapping[str, str]
    analysis: AnalysisEnvironment
    execution: ExecutionEnvironment
    capabilities: RuntimeCapabilities
    aliases: tuple[str, ...] = field(default_factory=tuple)

    def to_api_profile(self) -> dict[str, Any]:
        """Shape consumed by GET /runtimes and existing RUNTIME_PROFILES callers."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "python_version": self.python_version,
            "judge0_language_id": self.execution.language_id,
            "supports_packages": self.capabilities.supports_packages,
            "cpu_time_limit_seconds": self.capabilities.cpu_time_limit_seconds,
            "wall_time_limit_seconds": self.capabilities.wall_time_limit_seconds,
            "memory_limit_kb": self.capabilities.memory_limit_kb,
            "max_processes": self.capabilities.max_processes,
            "max_output_bytes": self.capabilities.max_output_bytes,
            "packages": dict(self.packages),
            "db_slug": self.db_slug,
            "analysis_python": self.analysis.python,
            "analysis_site_packages": self.analysis.site_packages,
            "analysis_extra_paths": list(self.analysis.extra_paths),
            "execution_python": self.execution.python,
            "execution_kind": self.execution.kind,
        }


def _enhanced_analysis() -> AnalysisEnvironment:
    return AnalysisEnvironment(
        root=ANALYSIS_RUNTIME_ROOT_POSIX,
        python=ANALYSIS_PYTHON_POSIX,
        site_packages=ANALYSIS_SITE_PACKAGES_POSIX,
        extra_paths=(ANALYSIS_SITE_PACKAGES_POSIX,),
    )


def _standard_analysis() -> AnalysisEnvironment:
    """Stdlib-only analysis; no shared third-party extraPaths."""
    return AnalysisEnvironment(
        root=ANALYSIS_RUNTIME_ROOT_POSIX,
        python=ANALYSIS_PYTHON_POSIX,
        site_packages=ANALYSIS_SITE_PACKAGES_POSIX,
        extra_paths=(),
    )


_STANDARD = RuntimeSpec(
    id=RUNTIME_PYTHON_STANDARD,
    name="Python Standard",
    description="Judge0 language 71 (Python 3.8.1). Stdlib only; no third-party packages.",
    python_version=STANDARD_PYTHON_VERSION,
    db_slug=DB_SLUG_STANDARD,
    db_profile="standard",
    packages={},
    analysis=_standard_analysis(),
    execution=ExecutionEnvironment(
        kind="judge0",
        python=None,
        root=None,
        language_id=71,
        public_untrusted_enabled=False,
    ),
    capabilities=RuntimeCapabilities(
        supports_packages=False,
        supports_intellisense_third_party=False,
        cpu_time_limit_seconds=5,
        wall_time_limit_seconds=10,
        memory_limit_kb=256000,
        max_processes=64,
        max_output_bytes=65536,
    ),
    aliases=("standard", "python", "judge0", DB_SLUG_STANDARD),
)

_ENHANCED = RuntimeSpec(
    id=RUNTIME_PYTHON_ENHANCED,
    name="Python Enhanced",
    description=(
        "Isolated executor with a fixed, security-reviewed package set. "
        "Trusted local testing only until production isolation review completes."
    ),
    python_version=ENHANCED_PYTHON_VERSION,
    db_slug=DB_SLUG_ENHANCED,
    db_profile="python_with_libs",
    packages=dict(APPROVED_EXECUTION_PACKAGES),
    analysis=_enhanced_analysis(),
    execution=ExecutionEnvironment(
        kind="enhanced-executor",
        python=EXECUTION_PYTHON_POSIX,
        root=EXECUTION_RUNTIME_ROOT_POSIX,
        language_id=None,
        public_untrusted_enabled=False,
    ),
    capabilities=RuntimeCapabilities(
        supports_packages=True,
        supports_intellisense_third_party=True,
        cpu_time_limit_seconds=5,
        wall_time_limit_seconds=15,
        memory_limit_kb=512000,
        max_processes=32,
        max_output_bytes=65536,
    ),
    aliases=("enhanced", "python-with-libs", "with-libs", DB_SLUG_ENHANCED),
)

RUNTIMES: dict[str, RuntimeSpec] = {
    RUNTIME_PYTHON_STANDARD: _STANDARD,
    RUNTIME_PYTHON_ENHANCED: _ENHANCED,
}


def normalize_runtime_id(value: str | None) -> str:
    if not value:
        return RUNTIME_PYTHON_STANDARD
    key = value.strip().lower().replace("_", "-")
    return _ALIASES.get(key, key)


def get_runtime(runtime_id: str | None) -> RuntimeSpec:
    canonical = normalize_runtime_id(runtime_id)
    spec = RUNTIMES.get(canonical)
    if spec is None:
        raise KeyError(f"Unknown runtime_id: {runtime_id!r}")
    return spec


def runtime_for_python_version(python_version: str | None) -> RuntimeSpec:
    """Map a project python_version string onto a registry spec."""
    raw = (python_version or ENHANCED_PYTHON_VERSION).strip()
    parts = [p for p in raw.split(".") if p.isdigit()]
    mm = f"{parts[0]}.{parts[1]}" if len(parts) >= 2 else (parts[0] if parts else "3.11")
    if mm.startswith("3.8"):
        return get_runtime(RUNTIME_PYTHON_STANDARD)
    return get_runtime(RUNTIME_PYTHON_ENHANCED)


def all_runtime_specs() -> list[RuntimeSpec]:
    return [RUNTIMES[RUNTIME_PYTHON_STANDARD], RUNTIMES[RUNTIME_PYTHON_ENHANCED]]


# Backward-compatible mapping used by execution_dispatch / lsp_service.
RUNTIME_PROFILES: dict[str, dict[str, Any]] = {
    spec.id: spec.to_api_profile() for spec in all_runtime_specs()
}
