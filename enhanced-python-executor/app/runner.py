"""Isolated trusted-local Python runner for the Enhanced runtime.

Isolation controls (trusted local / staging):
- Cleared environment (no app secrets)
- Per-execution temp workspace under /tmp/workspaces (tmpfs)
- Wall-clock timeout
- RLIMIT CPU / address space / nproc / fsize when available
- Optional network namespace via `unshare --net`
- Read-only site-packages from the baked /opt/runtime venv
- Output size caps

This is NOT a substitute for gVisor/Firecracker/nsjail for public untrusted code.
"""

from __future__ import annotations

import os
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any, Optional

RUNTIME_PYTHON = Path(os.environ.get("RUNTIME_PYTHON", "/opt/runtime/bin/python"))
WORK_ROOT = Path(os.environ.get("WORK_ROOT", "/tmp/workspaces"))
WALL_TIME = float(os.environ.get("WALL_TIME_LIMIT", "15"))
CPU_TIME = int(os.environ.get("CPU_TIME_LIMIT", "5"))
MEMORY_BYTES = int(os.environ.get("MEMORY_LIMIT_BYTES", str(512 * 1024 * 1024)))
MAX_PROCESSES = int(os.environ.get("MAX_PROCESSES", "32"))
MAX_OUTPUT = int(os.environ.get("MAX_OUTPUT_BYTES", "65536"))
MAX_FILE_BYTES = int(os.environ.get("MAX_FILE_BYTES", str(8 * 1024 * 1024)))
MAX_SOURCE_BYTES = int(os.environ.get("MAX_SOURCE_BYTES", "200000"))
USE_UNSHARE_NET = os.environ.get("USE_UNSHARE_NET", "1").strip().lower() in {
    "1",
    "true",
    "yes",
}


def _truncate(data: bytes, limit: int) -> tuple[str, bool]:
    truncated = len(data) > limit
    chunk = data[:limit]
    try:
        text = chunk.decode("utf-8", errors="replace")
    except Exception:
        text = chunk.decode("latin-1", errors="replace")
    if truncated:
        text += "\n...[output truncated]..."
    return text, truncated


def _child_maxrss_kb() -> Optional[int]:
    """Peak RSS of completed child processes, normalized to kilobytes."""
    try:
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        value = int(usage.ru_maxrss or 0)
        if value <= 0:
            return None
        # Linux reports KB; macOS reports bytes.
        if sys.platform == "darwin":
            return max(1, value // 1024)
        return value
    except Exception:
        return None


def _preexec() -> None:
    # Soft+hard limits for the child. Never raise — restricted containers
    # (no-new-privileges / dropped caps) may reject some limits or setsid.
    for lim, soft, hard in (
        (resource.RLIMIT_CPU, CPU_TIME, CPU_TIME + 1),
        (resource.RLIMIT_AS, MEMORY_BYTES, MEMORY_BYTES),
        (resource.RLIMIT_NPROC, MAX_PROCESSES, MAX_PROCESSES),
        (resource.RLIMIT_FSIZE, MAX_FILE_BYTES, MAX_FILE_BYTES),
        (resource.RLIMIT_CORE, 0, 0),
    ):
        try:
            resource.setrlimit(lim, (soft, hard))
        except Exception:
            pass
    try:
        os.setsid()
    except Exception:
        pass


def _unshare_net_available() -> bool:
    if not USE_UNSHARE_NET or not shutil.which("unshare"):
        return False
    try:
        probe = subprocess.run(
            ["unshare", "--net", "--", "true"],
            capture_output=True,
            timeout=2,
            check=False,
        )
        return probe.returncode == 0
    except Exception:
        return False


_UNSHARE_OK = None


def _build_command(script: Path) -> list[str]:
    global _UNSHARE_OK
    # -I: ignore PYTHON* env / user site; still loads the runtime venv site-packages.
    base = [str(RUNTIME_PYTHON), "-I", str(script.name)]
    if _UNSHARE_OK is None:
        _UNSHARE_OK = _unshare_net_available()
    if _UNSHARE_OK:
        return ["unshare", "--net", "--", *base]
    return base


def run_python(source_code: str, stdin: str = "") -> dict[str, Any]:
    raw = source_code.encode("utf-8")
    if len(raw) > MAX_SOURCE_BYTES:
        return {
            "token": str(uuid.uuid4()),
            "status_id": 6,
            "status": "Compilation Error",
            "output": "",
            "error": None,
            "compile_output": f"Source exceeds {MAX_SOURCE_BYTES} bytes",
            "execution_time": None,
            "memory_kb": None,
            "runtime_id": "python-enhanced",
        }

    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="run_", dir=str(WORK_ROOT)))
    script = work / "main.py"
    token = str(uuid.uuid4())
    started = time.monotonic()

    try:
        script.write_text(source_code, encoding="utf-8")
        env = {
            "PATH": "/opt/runtime/bin:/usr/bin:/bin",
            "HOME": str(work),
            "TMPDIR": str(work),
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "MPLBACKEND": "Agg",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "PYTHONNOUSERSITE": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        cmd = _build_command(script)
        popen_kwargs = {
            "cwd": str(work),
            "env": env,
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "preexec_fn": _preexec,
        }
        try:
            proc = subprocess.Popen(cmd, **popen_kwargs)
        except subprocess.SubprocessError:
            # Fallback without preexec if the sandbox rejects it entirely
            popen_kwargs.pop("preexec_fn", None)
            proc = subprocess.Popen(cmd, **popen_kwargs)
        try:
            out_b, err_b = proc.communicate(
                input=(stdin or "").encode("utf-8"),
                timeout=WALL_TIME,
            )
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                proc.kill()
            proc.wait(timeout=2)
            elapsed = time.monotonic() - started
            return {
                "token": token,
                "status_id": 5,
                "status": "Time Limit Exceeded",
                "output": "",
                "error": f"Wall time limit ({WALL_TIME}s) exceeded",
                "compile_output": None,
                "execution_time": round(elapsed, 3),
                "memory_kb": _child_maxrss_kb(),
                "runtime_id": "python-enhanced",
            }

        elapsed = time.monotonic() - started
        out, _ = _truncate(out_b or b"", MAX_OUTPUT)
        err, _ = _truncate(err_b or b"", MAX_OUTPUT)
        code = proc.returncode or 0
        memory_kb = _child_maxrss_kb()

        if code == 0:
            return {
                "token": token,
                "status_id": 3,
                "status": "Accepted",
                "output": out,
                "error": err or None,
                "compile_output": None,
                "execution_time": round(elapsed, 3),
                "memory_kb": memory_kb,
                "runtime_id": "python-enhanced",
            }

        if code in (-9, 137):
            status_id, status = 12, "Out of Memory"
        elif code < 0:
            status_id, status = 5, "Time Limit Exceeded"
        else:
            status_id, status = 11, "Runtime Error"

        return {
            "token": token,
            "status_id": status_id,
            "status": status,
            "output": out,
            "error": err or f"Process exited with code {code}",
            "compile_output": None,
            "execution_time": round(elapsed, 3),
            "memory_kb": memory_kb,
            "runtime_id": "python-enhanced",
        }
    finally:
        shutil.rmtree(work, ignore_errors=True)
