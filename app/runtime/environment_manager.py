"""Unified analysis/execution environment manager.

Resolves runtimes from the registry, trusted interpreters, import paths,
Pyright config, dependency health, and package availability. Never accepts
interpreter paths from API clients. Never executes user source.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from app.logger import logger
from app.runtime.registry import (
    ANALYSIS_PYTHON_POSIX,
    ANALYSIS_SITE_PACKAGES_POSIX,
    RUNTIME_PYTHON_ENHANCED,
    RUNTIME_PYTHON_STANDARD,
    get_runtime,
    normalize_runtime_id,
    runtime_for_python_version,
)
from app.runtime.registry import RuntimeSpec


@dataclass(frozen=True)
class PackageAvailability:
    name: str
    version: str | None
    catalogue_available: bool
    locked: bool
    analysis_available: bool
    execution_available: bool
    runtime_preinstalled: bool
    detail: str


@dataclass
class EnvironmentHealth:
    runtime_id: str
    python_version: str
    analysis_python: str
    analysis_python_present: bool
    analysis_site_packages: str
    analysis_site_packages_present: bool
    extra_paths: list[str] = field(default_factory=list)
    baked_packages_present: list[str] = field(default_factory=list)
    baked_packages_missing: list[str] = field(default_factory=list)
    ok: bool = False
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "runtime_id": self.runtime_id,
            "python_version": self.python_version,
            "analysis_python": self.analysis_python,
            "analysis_python_present": self.analysis_python_present,
            "analysis_site_packages": self.analysis_site_packages,
            "analysis_site_packages_present": self.analysis_site_packages_present,
            "extra_paths": self.extra_paths,
            "baked_packages_present": self.baked_packages_present,
            "baked_packages_missing": self.baked_packages_missing,
            "ok": self.ok,
            "notes": self.notes,
        }


def resolve_runtime(
    *,
    runtime_id: str | None = None,
    python_version: str | None = None,
) -> RuntimeSpec:
    if runtime_id:
        try:
            return get_runtime(runtime_id)
        except KeyError:
            logger.warning("Unknown runtime_id=%s; falling back to python_version", runtime_id)
    return runtime_for_python_version(python_version)


def trusted_analysis_python(spec: RuntimeSpec | None = None) -> str:
    spec = spec or get_runtime(RUNTIME_PYTHON_ENHANCED)
    return spec.analysis.python


def trusted_analysis_python_if_present(spec: RuntimeSpec | None = None) -> Optional[str]:
    path = trusted_analysis_python(spec)
    if Path(path).is_file():
        return path
    return None


def pyright_process_env() -> dict[str, str]:
    """Environment for pyright-langserver.

    Do **not** prepend /opt/analysis-runtime/bin to PATH. Pyright then treats
    that venv as the default workspace, logs a file/directory error +
    "No source files found", and never loads the tenant pyrightconfig.json.
    Third-party imports come from extraPaths in the generated config.
    """
    env = os.environ.copy()
    env.pop("VIRTUAL_ENV", None)
    env.pop("PYTHONHOME", None)
    return env


def operator_analysis_roots() -> list[str]:
    """Server-controlled extraPaths candidates only."""
    candidates: list[str] = []
    env = (os.environ.get("ANALYSIS_SITE_PACKAGES") or "").strip()
    if env:
        candidates.extend(p.strip() for p in env.split(os.pathsep) if p.strip())
    if ANALYSIS_SITE_PACKAGES_POSIX not in candidates:
        candidates.append(ANALYSIS_SITE_PACKAGES_POSIX)
    return candidates


def existing_shared_site_packages() -> list[str]:
    from app.services.lsp_service import shared_site_package_paths

    return list(shared_site_package_paths())


def resolve_import_paths(
    workspace: Path,
    spec: RuntimeSpec,
) -> tuple[list[str], list[str]]:
    """Return (top_level extraPaths, executionEnvironment extraPaths).

    Enhanced always publishes the canonical analysis site-packages path so
    generated pyrightconfig cannot drop /opt/analysis-runtime/... on rewrite.
    Overlay venvs are appended only when they contain real user libraries.
    """
    from app.services.lsp_service import project_overlay_site_package_paths

    top: list[str] = []
    if spec.capabilities.supports_intellisense_third_party:
        for path in spec.analysis.extra_paths:
            if path not in top:
                top.append(path)
    for path in existing_shared_site_packages():
        if path not in top:
            top.append(path)
    overlay = project_overlay_site_package_paths(workspace)
    env = list(top)
    for path in overlay:
        if path not in env:
            env.append(path)
    return top, env


def build_pyright_config(
    workspace: Path,
    *,
    runtime_id: str | None = None,
    python_version: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    spec = resolve_runtime(runtime_id=runtime_id, python_version=python_version)
    py_mm = ".".join(spec.python_version.split(".")[:2])
    top, env_paths = resolve_import_paths(workspace, spec)
    env_block: dict[str, Any] = {"root": "."}
    if env_paths:
        env_block["extraPaths"] = env_paths
    config: dict[str, Any] = {
        "pythonVersion": py_mm,
        "typeCheckingMode": "basic",
        "useLibraryCodeForTypes": True,
        "reportMissingImports": True,
        "reportMissingModuleSource": "warning",
        "exclude": [
            "**/.analysis-venv",
            "**/.analysis-venv/**",
            "**/__pycache__",
            "**/.analysis-meta.json",
        ],
        "executionEnvironments": [env_block],
    }
    if top:
        config["extraPaths"] = top
    elif spec.capabilities.supports_intellisense_third_party:
        logger.warning(
            "LSP workspace %s missing extraPaths for %s (expected %s)",
            workspace,
            spec.id,
            spec.analysis.site_packages,
        )
    meta = {
        "analysis_python_full": spec.python_version,
        "runtime_id": spec.id,
        "shared_extra_paths": top,
        "overlay_extra_paths": [p for p in env_paths if p not in top],
        "top_level_extra_paths": top,
        "venv_keys_omitted": True,
        "analysis_python": spec.analysis.python,
    }
    return config, meta


def write_pyright_config(
    workspace: Path,
    *,
    runtime_id: str | None = None,
    python_version: str | None = None,
) -> dict[str, Any]:
    workspace.mkdir(parents=True, exist_ok=True)
    config, meta = build_pyright_config(
        workspace, runtime_id=runtime_id, python_version=python_version
    )
    (workspace / "pyrightconfig.json").write_text(
        json.dumps(config, indent=2),
        encoding="utf-8",
    )
    (workspace / ".analysis-meta.json").write_text(
        json.dumps(meta, indent=2),
        encoding="utf-8",
    )
    main = workspace / "main.py"
    if not main.exists():
        main.write_text("# btcCode Studio analysis buffer\n", encoding="utf-8")
    return config


def environment_health(spec: RuntimeSpec | None = None) -> EnvironmentHealth:
    spec = spec or get_runtime(RUNTIME_PYTHON_ENHANCED)
    site = Path(spec.analysis.site_packages)
    py = Path(spec.analysis.python)
    present: list[str] = []
    missing: list[str] = []
    if spec.packages and site.is_dir():
        for name in spec.packages:
            # import names: scikit-learn → sklearn, pillow → PIL, biopython → Bio
            folder = {
                "scikit-learn": "sklearn",
                "pillow": "PIL",
                "biopython": "Bio",
            }.get(name, name.replace("-", "_"))
            if (site / folder).exists() or list(site.glob(f"{folder}-*")):
                present.append(name)
            else:
                missing.append(name)
    elif spec.packages:
        missing = list(spec.packages)
    notes: list[str] = []
    if not py.is_file():
        notes.append("analysis interpreter not present on this host")
    if spec.capabilities.supports_intellisense_third_party and not site.is_dir():
        notes.append("shared analysis site-packages directory is missing")
    ok = (not spec.capabilities.supports_intellisense_third_party) or (
        site.is_dir() and not missing
    )
    return EnvironmentHealth(
        runtime_id=spec.id,
        python_version=spec.python_version,
        analysis_python=spec.analysis.python,
        analysis_python_present=py.is_file(),
        analysis_site_packages=spec.analysis.site_packages,
        analysis_site_packages_present=site.is_dir(),
        extra_paths=list(spec.analysis.extra_paths),
        baked_packages_present=present,
        baked_packages_missing=missing,
        ok=ok,
        notes=notes,
    )


def package_status(
    name: str,
    version: str | None = None,
    *,
    locked: bool = False,
    catalogue_available: bool = True,
) -> PackageAvailability:
    spec = get_runtime(RUNTIME_PYTHON_ENHANCED)
    key = name.strip().lower().replace("_", "-")
    baked = spec.packages.get(key) or spec.packages.get(name.strip().lower())
    runtime_preinstalled = bool(baked) and (version is None or version == baked)
    analysis = runtime_preinstalled  # shared analysis env carries the baked set
    execution = runtime_preinstalled
    if runtime_preinstalled:
        detail = f"Preinstalled on {spec.id} ({baked}); IntelliSense without overlay install"
    elif locked:
        detail = "Locked in project manifest; overlay analysis after worker refresh"
        analysis = False
        execution = False
    elif catalogue_available:
        detail = "In catalogue; not part of the Enhanced baked set"
        analysis = False
        execution = False
    else:
        detail = "Not in approved catalogue"
    return PackageAvailability(
        name=name,
        version=version or baked,
        catalogue_available=catalogue_available,
        locked=locked,
        analysis_available=analysis,
        execution_available=execution,
        runtime_preinstalled=runtime_preinstalled,
        detail=detail,
    )


def assert_no_client_interpreter(path: str | None) -> None:
    if not path:
        return
    allowed = {
        ANALYSIS_PYTHON_POSIX,
        get_runtime(RUNTIME_PYTHON_ENHANCED).analysis.python,
        get_runtime(RUNTIME_PYTHON_STANDARD).analysis.python,
    }
    if path.replace("\\", "/") not in {p.replace("\\", "/") for p in allowed}:
        raise ValueError("Client-supplied interpreter paths are not allowed")
