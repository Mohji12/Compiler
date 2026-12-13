"""Pyright LSP session management and authenticated ticket gateway helpers."""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import User
from app.logger import logger
from app.runtime.approved_python_packages import (
    APPROVED_EXECUTION_PACKAGES,
    ENHANCED_PYTHON_VERSION,
    RUNTIME_PROFILES,
    RUNTIME_PYTHON_ENHANCED,
    RUNTIME_PYTHON_STANDARD,
)
from app.services.package_service import _get_owned_project

ROOT = Path(__file__).resolve().parents[2]
LS_ROOT = ROOT / "language-server"
DATA_ROOT = ROOT / "data" / "lsp-workspaces"
TICKET_TTL_SECONDS = 120
MAX_SESSIONS_PER_USER = 3
MAX_DOCUMENT_BYTES = 512_000
STANDARD_PYTHON_VERSION = RUNTIME_PROFILES[RUNTIME_PYTHON_STANDARD]["python_version"]
DEFAULT_SHARED_SITE_PACKAGES = Path(
    "/opt/analysis-runtime/lib/python3.11/site-packages"
)
ANALYSIS_RUNTIME_ROOT = Path("/opt/analysis-runtime")


@dataclass
class LspTicket:
    token: str
    user_id: int
    project_id: int
    expires_at: float


@dataclass
class LspSession:
    session_id: str
    user_id: int
    project_id: int
    workspace: Path
    process: asyncio.subprocess.Process
    created_at: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)


_tickets: dict[str, LspTicket] = {}
_sessions: dict[str, LspSession] = {}
_user_sessions: dict[int, set[str]] = {}


def _pyright_cmd() -> list[str]:
    # Container / production override (absolute path to pyright-langserver)
    override = getattr(settings, "pyright_langserver_bin", None) or ""
    if override:
        return [override, "--stdio"]
    env_bin = (os.environ.get("PYRIGHT_LANGSERVER_BIN") or "").strip()
    if env_bin:
        return [env_bin, "--stdio"]

    # Prefer package entrypoint + node (works when npm bin wrappers break under COPY)
    pkg_entry = Path("/usr/local/lib/node_modules/pyright/langserver.index.js")
    node_bin = shutil.which("node")
    if pkg_entry.exists() and node_bin:
        return [node_bin, str(pkg_entry), "--stdio"]

    win = LS_ROOT / ".venv" / "Scripts" / "pyright-langserver.exe"
    nix = LS_ROOT / ".venv" / "bin" / "pyright-langserver"
    if win.exists():
        return [str(win), "--stdio"]
    if nix.exists():
        return [str(nix), "--stdio"]
    # Fallback to PATH (containers install pyright globally)
    return ["pyright-langserver", "--stdio"]


def workspace_for(user_id: int, project_id: int) -> Path:
    path = DATA_ROOT / f"user_{user_id}" / f"project_{project_id}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def major_minor_python_version(python_version: str | None) -> str:
    """Normalize e.g. 3.11.11 -> 3.11 for Pyright pythonVersion."""
    raw = (python_version or ENHANCED_PYTHON_VERSION).strip()
    parts = [p for p in raw.split(".") if p.isdigit()]
    if len(parts) >= 2:
        return f"{parts[0]}.{parts[1]}"
    if parts:
        return parts[0]
    return "3.11"


def resolve_analysis_python_version(
    python_version: str | None = None,
    *,
    runtime_id: str | None = None,
) -> str:
    """Pick analysis Python version from runtime selection or project field."""
    if runtime_id:
        profile = RUNTIME_PROFILES.get(runtime_id)
        if profile and profile.get("python_version"):
            return str(profile["python_version"])
    if python_version:
        return python_version.strip()
    return ENHANCED_PYTHON_VERSION


def _server_controlled_analysis_candidates() -> list[str]:
    """Operator/image paths only — never accept filesystem paths from API clients."""
    candidates: list[str] = []
    env = (os.environ.get("ANALYSIS_SITE_PACKAGES") or "").strip()
    if env:
        candidates.extend(p.strip() for p in env.split(os.pathsep) if p.strip())
    default = str(DEFAULT_SHARED_SITE_PACKAGES)
    if default not in candidates:
        candidates.append(default)
    return candidates


def _is_server_controlled_analysis_path(path: Path) -> bool:
    """True when path equals an operator-configured analysis candidate."""
    try:
        resolved = path.resolve()
    except OSError:
        return False
    for entry in _server_controlled_analysis_candidates():
        try:
            if resolved == Path(entry).resolve():
                return True
        except OSError:
            continue
    return False


def shared_site_package_paths() -> list[str]:
    """Immutable shared analysis site-packages (baked Enhanced set + stubs).

    Paths come only from ANALYSIS_SITE_PACKAGES / image defaults — never from users.
    """
    paths: list[str] = []
    for candidate in _server_controlled_analysis_candidates():
        path = Path(candidate)
        if not path.is_dir():
            continue
        if not _is_server_controlled_analysis_path(path):
            logger.warning("Ignoring non-approved analysis path: %s", path)
            continue
        # Prefer the operator-configured path string so pyrightconfig always
        # contains /opt/analysis-runtime/... rather than a resolved symlink.
        configured = candidate
        resolved = str(path.resolve())
        for entry in (configured, resolved):
            if entry not in paths:
                paths.append(entry)
    return paths


def analysis_interpreter_path() -> Optional[str]:
    """Python binary that has the shared Enhanced packages (not FastAPI /opt/venv)."""
    for candidate in (
        ANALYSIS_RUNTIME_ROOT / "bin" / "python",
        ANALYSIS_RUNTIME_ROOT / "bin" / "python3",
        ANALYSIS_RUNTIME_ROOT / "Scripts" / "python.exe",
    ):
        if candidate.is_file():
            return str(candidate)
    return None


def pyright_subprocess_env() -> dict[str, str]:
    """Run Pyright with the analysis interpreter first on PATH.

    FastAPI's image PATH starts with /opt/venv/bin (no numpy/pandas). Pyright
    discovers `python` from PATH; pointing it at analysis-runtime makes
    third-party imports resolve even before extraPaths are applied.
    """
    env = os.environ.copy()
    bindir = ANALYSIS_RUNTIME_ROOT / "bin"
    if not bindir.is_dir():
        bindir = ANALYSIS_RUNTIME_ROOT / "Scripts"
    if bindir.is_dir():
        env["PATH"] = f"{bindir}{os.pathsep}{env.get('PATH', '')}"
    return env


def extra_paths_for_workspace(workspace: Path) -> list[str]:
    """Shared analysis roots plus any real project overlay site-packages."""
    paths: list[str] = []
    for path in [*shared_site_package_paths(), *project_overlay_site_package_paths(workspace)]:
        if path not in paths:
            paths.append(path)
    return paths


def configuration_item_result(
    item: dict[str, Any],
    *,
    extra_paths: list[str],
    python_path: str | None,
) -> Any:
    """Answer one workspace/configuration item without wiping extraPaths."""
    section = str(item.get("section") or "")
    analysis_block = {
        "extraPaths": list(extra_paths),
        "useLibraryCodeForTypes": True,
        "autoSearchPaths": True,
    }
    if section in {"python.analysis.extraPaths", "python.autoComplete.extraPaths"}:
        return list(extra_paths)
    if section in {"python.pythonPath", "python.defaultInterpreterPath"}:
        return python_path
    if section == "python.analysis":
        return analysis_block
    if section == "python":
        result: dict[str, Any] = {"analysis": analysis_block}
        if python_path:
            result["pythonPath"] = python_path
            result["defaultInterpreterPath"] = python_path
        return result
    return {}


def _overlay_site_packages_has_user_libs(site_packages: Path) -> bool:
    """True when the overlay venv has more than a bare pip/setuptools bootstrap."""
    if not site_packages.is_dir():
        return False
    skip = {
        "pip",
        "pip-_vendor",
        "setuptools",
        "pkg_resources",
        "wheel",
        "distutils",
        "_distutils_hack",
        "__pycache__",
    }
    for entry in site_packages.iterdir():
        name = entry.name
        if name.endswith(".dist-info") or name.endswith(".egg-info"):
            proj = name.rsplit("-", 1)[0].lower().replace("_", "-")
            if proj in {"pip", "setuptools", "wheel"}:
                continue
            return True
        if entry.is_dir() and name.lower().replace("_", "-") not in skip and not name.startswith("~"):
            return True
        if entry.suffix == ".py" and name not in {"sitecustomize.py", "usercustomize.py"}:
            return True
    return False


def project_overlay_site_package_paths(workspace: Path) -> list[str]:
    """Per-project analysis-venv site-packages (only when real overlay packages exist).

    Empty/bootstrap venvs must NOT be added to Pyright extraPaths — doing so has
    been observed to stall textDocument/completion after didOpen while initialize
    still succeeds.
    """
    roots = [
        workspace / ".analysis-venv" / "Lib" / "site-packages",
        workspace / ".analysis-venv" / "lib" / "site-packages",
    ]
    venv_lib = workspace / ".analysis-venv" / "lib"
    if venv_lib.is_dir():
        roots.extend(sorted(venv_lib.glob("python*/site-packages")))
    out: list[str] = []
    for path in roots:
        if path.is_dir() and _overlay_site_packages_has_user_libs(path):
            resolved = str(path.resolve())
            if resolved not in out:
                out.append(resolved)
    return out


def shared_analysis_available() -> bool:
    return bool(shared_site_package_paths())


def shared_covers_package(package_name: str, version: str) -> bool:
    """True when the shared analysis env already provides this baked pin."""
    if not shared_analysis_available():
        return False
    from app.services.package_service import normalize_package_name

    key = normalize_package_name(package_name or "")
    approved = {
        normalize_package_name(name): pin for name, pin in APPROVED_EXECUTION_PACKAGES.items()
    }
    return approved.get(key) == version


def ensure_workspace_config(
    workspace: Path,
    *,
    python_version: str | None = None,
    runtime_id: str | None = None,
) -> dict[str, Any]:
    """Write/overwrite pyrightconfig.json from runtime-aware Python version + shared paths.

    Always sets **top-level** ``extraPaths`` for Enhanced (and whenever the shared
    analysis root exists). Nested ``executionEnvironments[].extraPaths`` keeps the
    shared root plus any project overlay site-packages. Rewrites on ticket, session,
    refresh, and workspace refresh scripts so manual edits are not required and
    restarts never drop the global shared path.
    """
    full_version = resolve_analysis_python_version(python_version, runtime_id=runtime_id)
    py_mm = major_minor_python_version(full_version)
    resolved_runtime = runtime_id or (
        RUNTIME_PYTHON_ENHANCED
        if py_mm.startswith("3.11")
        else RUNTIME_PYTHON_STANDARD
    )
    shared = shared_site_package_paths()
    overlay = project_overlay_site_package_paths(workspace)
    # Top-level: shared analysis deps only (Pyright resolves imports from here).
    # Required for Enhanced IntelliSense; also applied when shared root is present
    # so baked packages remain analyzable without per-project reinstall.
    top_level_extra = list(shared)
    # Execution env: shared + project-specific overlay packages.
    env_extra: list[str] = []
    for path in [*shared, *overlay]:
        if path not in env_extra:
            env_extra.append(path)
    env_block: dict[str, Any] = {"root": "."}
    if env_extra:
        env_block["extraPaths"] = env_extra

    # IMPORTANT: do NOT set venv/venvPath to ".analysis-venv" for the language
    # server. Pyright-langserver can block indefinitely on textDocument/completion
    # when that venv is empty/partial (confirmed locally: initialize OK, completion
    # never returns). Overlay site-packages are exposed via extraPaths instead;
    # the venv still exists for pip installs by the package worker.
    config: dict[str, Any] = {
        "pythonVersion": py_mm,
        "typeCheckingMode": "basic",
        "useLibraryCodeForTypes": True,
        "reportMissingImports": True,
        "reportMissingModuleSource": "warning",
        # Keep pip overlay trees out of the program — they are import roots via extraPaths.
        "exclude": [
            "**/.analysis-venv",
            "**/.analysis-venv/**",
            "**/__pycache__",
            "**/.analysis-meta.json",
        ],
        "executionEnvironments": [env_block],
    }
    # Permanent: top-level extraPaths must survive every rewrite (EC2 confirmed need).
    if top_level_extra:
        config["extraPaths"] = top_level_extra
    elif py_mm.startswith("3.11"):
        logger.warning(
            "LSP workspace %s missing shared analysis site-packages "
            "(expected %s); numpy/pandas imports will be unresolved",
            workspace,
            DEFAULT_SHARED_SITE_PACKAGES,
        )

    meta = {
        "analysis_python_full": full_version,
        "runtime_id": resolved_runtime,
        "shared_extra_paths": shared,
        "overlay_extra_paths": overlay,
        "top_level_extra_paths": top_level_extra,
        "venv_keys_omitted": True,
    }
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


def ensure_analysis_venv(workspace: Path) -> Path:
    """Create a thin per-project venv for overlays (shared deps live in /opt/analysis-runtime)."""
    venv_dir = workspace / ".analysis-venv"
    if (venv_dir / "Scripts" / "python.exe").exists() or (venv_dir / "bin" / "python").exists():
        return venv_dir
    creator = LS_ROOT / ".venv" / "Scripts" / "python.exe"
    if not creator.exists():
        creator = Path(shutil.which("python") or "python")
    subprocess.run(
        [str(creator), "-m", "venv", str(venv_dir)],
        check=False,
        capture_output=True,
        text=True,
    )
    return venv_dir


def analysis_python(workspace: Path) -> Optional[Path]:
    win = workspace / ".analysis-venv" / "Scripts" / "python.exe"
    nix = workspace / ".analysis-venv" / "bin" / "python"
    if win.exists():
        return win
    if nix.exists():
        return nix
    return None


def sync_project_source(workspace: Path, source_code: str | None) -> None:
    text = source_code if source_code is not None else ""
    if len(text.encode("utf-8")) > MAX_DOCUMENT_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Document exceeds IntelliSense size limit",
        )
    (workspace / "main.py").write_text(text, encoding="utf-8")


def _runtime_id_for_project_version(python_version: str | None) -> str:
    mm = major_minor_python_version(python_version)
    if mm.startswith("3.11"):
        return RUNTIME_PYTHON_ENHANCED
    if mm.startswith("3.8"):
        return RUNTIME_PYTHON_STANDARD
    return RUNTIME_PYTHON_ENHANCED


def refresh_project_packages(db: Session, *, user: User, project_id: int) -> dict[str, Any]:
    """Sync locked packages into the isolated analysis overlay (not Judge0 / not FastAPI venv)."""
    from app.services.package_service import _is_runtime_ready_version

    project = _get_owned_project(db, user=user, project_id=project_id)
    workspace = workspace_for(user.id, project.id)
    runtime_id = _runtime_id_for_project_version(project.python_version)
    ensure_analysis_venv(workspace)
    ensure_workspace_config(
        workspace,
        python_version=project.python_version or ENHANCED_PYTHON_VERSION,
        runtime_id=runtime_id,
    )
    py = analysis_python(workspace)
    if py is None:
        return {
            "ok": False,
            "message": "Analysis venv is not available. Install language-server/.venv first.",
            "installed": [],
            "failed": [],
        }

    overlay_lines: list[str] = []
    covered_shared: list[str] = []
    for dep in project.dependencies:
        if not dep.package:
            continue
        pin = f"{dep.package.name}=={dep.locked_version}"
        if shared_covers_package(dep.package.name, dep.locked_version):
            covered_shared.append(pin)
            continue
        overlay_lines.append(pin)

    req_file = workspace / "requirements.lock.txt"
    req_file.write_text(
        "\n".join(overlay_lines) + ("\n" if overlay_lines else ""),
        encoding="utf-8",
    )

    installed: list[str] = []
    failed: list[str] = []
    if overlay_lines:
        proc = subprocess.run(
            [
                str(py),
                "-m",
                "pip",
                "install",
                "--disable-pip-version-check",
                "-r",
                str(req_file),
            ],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        if proc.returncode == 0:
            installed = list(overlay_lines)
        else:
            failed = list(overlay_lines)
            logger.warning(
                "LSP pip install failed for project %s: %s",
                project_id,
                (proc.stderr or "")[-500:],
            )
            return {
                "ok": False,
                "message": "Failed to install one or more packages into the analysis environment",
                "installed": [],
                "failed": failed,
                "detail": (proc.stderr or proc.stdout or "")[-1000:],
            }

    for dep in project.dependencies:
        name = dep.package.name if dep.package else ""
        dep.runtime_ready = bool(name and _is_runtime_ready_version(name, dep.locked_version))
        dep.status = "locked"
        db.add(dep)

    # Rewrite config after pip so real overlay site-packages enter extraPaths.
    ensure_workspace_config(
        workspace,
        python_version=project.python_version or ENHANCED_PYTHON_VERSION,
        runtime_id=runtime_id,
    )

    analysis_packages = covered_shared + installed
    base = dict(project.lockfile_json or {})
    packages = dict(base.get("packages") or {})
    lock = {
        **base,
        "packages": packages,
        "analysis_ready": True,
        "analysis_packages": analysis_packages,
        "shared_analysis": shared_analysis_available(),
        "analysis_python": project.python_version or ENHANCED_PYTHON_VERSION,
    }
    project.lockfile_json = lock
    db.add(project)
    db.commit()

    return {
        "ok": True,
        "message": (
            "Analysis environment refreshed"
            if (installed or covered_shared)
            else "No locked packages to install"
        ),
        "installed": installed,
        "shared_covered": covered_shared,
        "failed": failed,
        "workspace": str(workspace),
        "python_version": major_minor_python_version(
            project.python_version or ENHANCED_PYTHON_VERSION
        ),
        "shared_analysis": shared_analysis_available(),
    }


def issue_ticket(db: Session, *, user: User, project_id: int) -> dict[str, Any]:
    if not getattr(settings, "lsp_enabled", True):
        raise HTTPException(status_code=503, detail="IntelliSense language server is disabled")
    project = _get_owned_project(db, user=user, project_id=project_id)
    workspace = workspace_for(user.id, project.id)
    runtime_id = _runtime_id_for_project_version(project.python_version)
    ensure_workspace_config(
        workspace,
        python_version=project.python_version or ENHANCED_PYTHON_VERSION,
        runtime_id=runtime_id,
    )
    # Do not create .analysis-venv here — empty overlay site-packages in extraPaths
    # stall Pyright completion. Venv is created only during package refresh/pip install.
    sync_project_source(workspace, project.source_code)

    token = secrets.token_urlsafe(32)
    _tickets[token] = LspTicket(
        token=token,
        user_id=user.id,
        project_id=project.id,
        expires_at=time.time() + TICKET_TTL_SECONDS,
    )
    return {
        "ticket": token,
        "expires_in": TICKET_TTL_SECONDS,
        "project_id": project.id,
        "ws_path": "/api/v1/lsp/ws",
        "pyright_available": _pyright_available(),
        "python_version": major_minor_python_version(
            project.python_version or ENHANCED_PYTHON_VERSION
        ),
        "shared_analysis": shared_analysis_available(),
    }


def _pyright_available() -> bool:
    cmd = _pyright_cmd()
    # node /path/to/langserver.index.js --stdio
    if len(cmd) >= 3 and Path(cmd[0]).name in {"node", "node.exe"}:
        return Path(cmd[1]).exists()
    if cmd[0].endswith(("pyright-langserver.exe", "pyright-langserver")):
        return Path(cmd[0]).exists() or shutil.which("pyright-langserver") is not None
    return shutil.which(cmd[0]) is not None


def consume_ticket(ticket: str) -> LspTicket:
    item = _tickets.pop(ticket, None)
    if item is None or item.expires_at < time.time():
        raise HTTPException(status_code=401, detail="Invalid or expired LSP ticket")
    return item


def lsp_status() -> dict[str, Any]:
    return {
        "enabled": True,
        "pyright_available": _pyright_available(),
        "active_sessions": len(_sessions),
        "max_sessions_per_user": MAX_SESSIONS_PER_USER,
        "max_document_bytes": MAX_DOCUMENT_BYTES,
        "shared_analysis": shared_analysis_available(),
        "shared_site_packages": shared_site_package_paths(),
        "enhanced_python_version": ENHANCED_PYTHON_VERSION,
        "standard_python_version": STANDARD_PYTHON_VERSION,
        "notes": [
            "IntelliSense uses isolated analysis environments, not Judge0.",
            "Approved Enhanced packages resolve via a shared read-only analysis site-packages path.",
            "Project-specific overlays install only non-baked locked packages into .analysis-venv.",
            "Execution of third-party imports still requires the Enhanced runtime baked set.",
        ],
    }


def _load_project_python_version(project_id: int) -> str:
    from app.db.models import PythonProject
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        project = db.get(PythonProject, project_id)
        if project and project.python_version:
            return project.python_version
        return ENHANCED_PYTHON_VERSION
    finally:
        db.close()


async def start_session(*, user_id: int, project_id: int) -> LspSession:
    owned = _user_sessions.get(user_id, set())
    if len(owned) >= MAX_SESSIONS_PER_USER:
        # Drop oldest
        oldest_id = min(owned, key=lambda sid: _sessions[sid].created_at)
        await stop_session(oldest_id)

    workspace = workspace_for(user_id, project_id)
    python_version = _load_project_python_version(project_id)
    runtime_id = _runtime_id_for_project_version(python_version)
    ensure_workspace_config(
        workspace,
        python_version=python_version,
        runtime_id=runtime_id,
    )
    # Intentionally skip ensure_analysis_venv — see issue_ticket note.

    cmd = _pyright_cmd()
    if not _pyright_available():
        raise HTTPException(
            status_code=503,
            detail="Pyright language server is not installed. See language-server/README.md",
        )

    cfg_path = workspace / "pyrightconfig.json"
    try:
        cfg_preview = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception:
        cfg_preview = {}
    logger.info(
        "Starting Pyright LSP cmd=%s cwd=%s python=%s runtime=%s "
        "extraPaths=%s pythonVersion=%s",
        cmd,
        workspace,
        major_minor_python_version(python_version),
        runtime_id,
        cfg_preview.get("extraPaths") or [],
        cfg_preview.get("pythonVersion"),
    )
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=str(workspace),
        env=pyright_subprocess_env(),
        limit=1024 * 1024,
    )
    # Fail fast if the process exits before we can speak LSP (broken binary/path).
    # Drain stderr concurrently so a noisy startup cannot fill the pipe.
    async def _drain_stderr_briefly() -> bytes:
        if not process.stderr:
            return b""
        chunks: list[bytes] = []
        try:
            while True:
                line = await asyncio.wait_for(process.stderr.readline(), timeout=0.05)
                if not line:
                    break
                chunks.append(line)
                if sum(len(c) for c in chunks) > 8000:
                    break
        except asyncio.TimeoutError:
            pass
        return b"".join(chunks)

    await asyncio.sleep(0.05)
    startup_err = await _drain_stderr_briefly()
    if process.returncode is not None:
        detail = startup_err.decode("utf-8", errors="replace")[-1500:]
        logger.error(
            "Pyright exited immediately code=%s stderr=%s",
            process.returncode,
            detail,
        )
        raise HTTPException(
            status_code=503,
            detail=(
                f"Pyright language server failed to start "
                f"(exit {process.returncode}): {detail or 'no stderr'}"
            ),
        )
    if startup_err:
        logger.info(
            "pyright_stderr startup session_pending msg=%s",
            startup_err.decode("utf-8", errors="replace")[:240],
        )

    session_id = secrets.token_urlsafe(24)
    session = LspSession(
        session_id=session_id,
        user_id=user_id,
        project_id=project_id,
        workspace=workspace,
        process=process,
    )
    _sessions[session_id] = session
    _user_sessions.setdefault(user_id, set()).add(session_id)
    logger.info(
        "LSP session started id=%s user=%s project=%s",
        session_id,
        user_id,
        project_id,
    )
    return session


async def stop_session(session_id: str) -> None:
    session = _sessions.pop(session_id, None)
    if not session:
        return
    _user_sessions.get(session.user_id, set()).discard(session_id)
    try:
        if session.process.stdin:
            session.process.stdin.close()
        session.process.terminate()
        try:
            await asyncio.wait_for(session.process.wait(), timeout=3)
        except asyncio.TimeoutError:
            session.process.kill()
    except ProcessLookupError:
        pass
    logger.info("LSP session stopped id=%s", session_id)


def encode_lsp_message(payload: dict[str, Any]) -> bytes:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
    return header + body


class LspFrameReader:
    def __init__(self, stream: asyncio.StreamReader):
        self.stream = stream
        self.buffer = bytearray()

    async def read_message(self) -> Optional[dict[str, Any]]:
        while True:
            header_end = self.buffer.find(b"\r\n\r\n")
            if header_end == -1:
                chunk = await self.stream.read(4096)
                if not chunk:
                    return None
                self.buffer.extend(chunk)
                # Guard against unbounded garbage without a header delimiter.
                if len(self.buffer) > 1_000_000:
                    raise ValueError("LSP header exceeds 1MB without delimiter")
                continue
            header = bytes(self.buffer[:header_end]).decode("ascii", errors="ignore")
            length = 0
            for line in header.split("\r\n"):
                if line.lower().startswith("content-length:"):
                    length = int(line.split(":", 1)[1].strip())
            if length < 0 or length > 8_000_000:
                # Drop the bad header and resync rather than hanging forever.
                del self.buffer[: header_end + 4]
                raise ValueError(f"Invalid LSP Content-Length: {length}")
            body_start = header_end + 4
            while len(self.buffer) < body_start + length:
                chunk = await self.stream.read(4096)
                if not chunk:
                    return None
                self.buffer.extend(chunk)
            body = bytes(self.buffer[body_start : body_start + length])
            del self.buffer[: body_start + length]
            return json.loads(body.decode("utf-8"))
