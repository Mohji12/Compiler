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
from app.services.package_service import _get_owned_project

ROOT = Path(__file__).resolve().parents[2]
LS_ROOT = ROOT / "language-server"
DATA_ROOT = ROOT / "data" / "lsp-workspaces"
TICKET_TTL_SECONDS = 120
MAX_SESSIONS_PER_USER = 3
MAX_DOCUMENT_BYTES = 512_000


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


def ensure_workspace_config(workspace: Path, *, python_version: str = "3.8") -> None:
    config = {
        "pythonVersion": ".".join(python_version.split(".")[:2]) if python_version else "3.8",
        "typeCheckingMode": "basic",
        "useLibraryCodeForTypes": True,
        "reportMissingImports": True,
        "reportMissingModuleSource": "warning",
        "venvPath": ".",
        "venv": ".analysis-venv",
        "executionEnvironments": [{"root": "."}],
    }
    (workspace / "pyrightconfig.json").write_text(
        json.dumps(config, indent=2),
        encoding="utf-8",
    )
    main = workspace / "main.py"
    if not main.exists():
        main.write_text("# btcCode Studio analysis buffer\n", encoding="utf-8")


def ensure_analysis_venv(workspace: Path) -> Path:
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


def refresh_project_packages(db: Session, *, user: User, project_id: int) -> dict[str, Any]:
    """Install locked packages into the isolated analysis venv (not Judge0)."""
    project = _get_owned_project(db, user=user, project_id=project_id)
    workspace = workspace_for(user.id, project.id)
    ensure_workspace_config(workspace, python_version=project.python_version)
    ensure_analysis_venv(workspace)
    py = analysis_python(workspace)
    if py is None:
        return {
            "ok": False,
            "message": "Analysis venv is not available. Install language-server/.venv first.",
            "installed": [],
            "failed": [],
        }

    req_lines = []
    for dep in project.dependencies:
        if dep.package:
            req_lines.append(f"{dep.package.name}=={dep.locked_version}")
    req_file = workspace / "requirements.lock.txt"
    req_file.write_text("\n".join(req_lines) + ("\n" if req_lines else ""), encoding="utf-8")

    installed: list[str] = []
    failed: list[str] = []
    if req_lines:
        proc = subprocess.run(
            [str(py), "-m", "pip", "install", "--disable-pip-version-check", "-r", str(req_file)],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        if proc.returncode == 0:
            installed = req_lines
            from app.services.package_service import _is_runtime_ready_version

            for dep in project.dependencies:
                name = dep.package.name if dep.package else ""
                # execution_available only when Enhanced baked pin matches
                dep.runtime_ready = bool(
                    name and _is_runtime_ready_version(name, dep.locked_version)
                )
                dep.status = "locked"
                db.add(dep)
            # New dict so SQLAlchemy JSON mutation is detected
            base = dict(project.lockfile_json or {})
            packages = dict(base.get("packages") or {})
            lock = {
                **base,
                "packages": packages,
                "analysis_ready": True,
                "analysis_packages": list(req_lines),
            }
            project.lockfile_json = lock
            db.add(project)
            db.commit()
        else:
            failed = req_lines
            logger.warning("LSP pip install failed for project %s: %s", project_id, proc.stderr[-500:])
            return {
                "ok": False,
                "message": "Failed to install one or more packages into the analysis environment",
                "installed": [],
                "failed": failed,
                "detail": (proc.stderr or proc.stdout)[-1000:],
            }

    return {
        "ok": True,
        "message": "Analysis environment refreshed" if installed else "No locked packages to install",
        "installed": installed,
        "failed": failed,
        "workspace": str(workspace),
    }


def issue_ticket(db: Session, *, user: User, project_id: int) -> dict[str, Any]:
    if not getattr(settings, "lsp_enabled", True):
        raise HTTPException(status_code=503, detail="IntelliSense language server is disabled")
    project = _get_owned_project(db, user=user, project_id=project_id)
    workspace = workspace_for(user.id, project.id)
    ensure_workspace_config(workspace, python_version=project.python_version)
    ensure_analysis_venv(workspace)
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
        "notes": [
            "IntelliSense uses isolated analysis environments, not Judge0.",
            "Locked packages become completable after analysis-env refresh installs them.",
            "Judge0 execution still has no third-party libraries unless an enhanced runtime is enabled.",
        ],
    }


async def start_session(*, user_id: int, project_id: int) -> LspSession:
    owned = _user_sessions.get(user_id, set())
    if len(owned) >= MAX_SESSIONS_PER_USER:
        # Drop oldest
        oldest_id = min(owned, key=lambda sid: _sessions[sid].created_at)
        await stop_session(oldest_id)

    workspace = workspace_for(user_id, project_id)
    ensure_workspace_config(workspace)
    ensure_analysis_venv(workspace)

    cmd = _pyright_cmd()
    if not _pyright_available():
        raise HTTPException(
            status_code=503,
            detail="Pyright language server is not installed. See language-server/README.md",
        )

    logger.info("Starting Pyright LSP cmd=%s cwd=%s", cmd, workspace)
    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        cwd=str(workspace),
    )
    # Fail fast if the process exits before we can speak LSP (broken binary/path).
    await asyncio.sleep(0.15)
    if process.returncode is not None:
        err = b""
        if process.stderr:
            try:
                err = await asyncio.wait_for(process.stderr.read(), timeout=1.0)
            except Exception:  # noqa: BLE001
                err = b""
        detail = (err or b"").decode("utf-8", errors="replace")[-1500:]
        logger.error(
            "Pyright exited immediately code=%s stderr=%s",
            process.returncode,
            detail,
        )
        raise HTTPException(
            status_code=503,
            detail=f"Pyright language server failed to start (exit {process.returncode}): {detail or 'no stderr'}",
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
    logger.info("LSP session started id=%s user=%s project=%s", session_id, user_id, project_id)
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
                continue
            header = bytes(self.buffer[:header_end]).decode("ascii", errors="ignore")
            length = 0
            for line in header.split("\r\n"):
                if line.lower().startswith("content-length:"):
                    length = int(line.split(":", 1)[1].strip())
            body_start = header_end + 4
            while len(self.buffer) < body_start + length:
                chunk = await self.stream.read(4096)
                if not chunk:
                    return None
                self.buffer.extend(chunk)
            body = bytes(self.buffer[body_start : body_start + length])
            del self.buffer[: body_start + length]
            return json.loads(body.decode("utf-8"))
