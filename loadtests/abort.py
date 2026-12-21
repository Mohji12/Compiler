"""Automatic abort conditions for Locust runs.

Observes load-generator CPU/memory and Locust fail ratio / p95.
Does NOT SSH into EC2 — target host metrics require separate monitoring.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Optional

from locust import events
from locust.env import Environment

logger = logging.getLogger("loadtests.abort")

_started_at = 0.0
_aborted = False
_cfg: Any = None


def bind_abort(environment: Environment, cfg: Any) -> None:
    global _cfg, _started_at, _aborted
    _cfg = cfg
    _started_at = time.monotonic()
    _aborted = False

    @events.test_start.add_listener
    def _on_start(environment: Environment, **kwargs: Any) -> None:  # noqa: ARG001
        logger.info(
            "Abort armed: error_rate>%.2f p95>%.0fms cpu>%.0f%% mem>%.0f%%",
            cfg.abort_error_rate,
            cfg.abort_p95_ms,
            cfg.abort_cpu_percent,
            cfg.abort_mem_percent,
        )

    @events.quit.add_listener
    def _on_quit(exit_code: int, **kwargs: Any) -> None:  # noqa: ARG001
        if _aborted:
            logger.warning("Locust quit after abort (exit=%s)", exit_code)

    @events.spawning_complete.add_listener
    def _arm_checker(user_count: int, **kwargs: Any) -> None:  # noqa: ARG001
        # Periodic check via Locust's report interval hook
        pass

    @events.report_to_master.add_listener
    def _noop(**kwargs: Any) -> None:
        pass

    # Locust fires request events; check aggregate stats periodically via heartbeat
    last_check = {"t": 0.0}

    @events.request.add_listener
    def _maybe_check(
        request_type: str,
        name: str,
        response_time: float,
        response_length: int,
        response: Any,
        context: Any,
        exception: Optional[BaseException],
        start_time: float,
        url: str,
        **kwargs: Any,
    ) -> None:
        now = time.monotonic()
        if now - last_check["t"] < 2.0:
            return
        last_check["t"] = now
        _evaluate(environment)


def _evaluate(environment: Environment) -> None:
    global _aborted
    if _aborted or _cfg is None or environment.runner is None:
        return

    stats = environment.stats.total
    total = stats.num_requests
    if total < 10:
        return

    fail_ratio = stats.fail_ratio
    # Locust get_response_time_percentile returns seconds in some versions; treat as ms if large
    p95 = stats.get_response_time_percentile(0.95) or 0.0
    if p95 < 50:  # likely seconds
        p95_ms = p95 * 1000.0
    else:
        p95_ms = p95

    cpu = mem = 0.0
    try:
        import psutil

        cpu = float(psutil.cpu_percent(interval=None))
        mem = float(psutil.virtual_memory().percent)
    except Exception:
        pass

    reasons: list[str] = []
    if fail_ratio > _cfg.abort_error_rate:
        reasons.append(f"error_rate={fail_ratio:.3f}>{_cfg.abort_error_rate}")
    if p95_ms > _cfg.abort_p95_ms:
        reasons.append(f"p95_ms={p95_ms:.0f}>{_cfg.abort_p95_ms}")
    if cpu >= _cfg.abort_cpu_percent:
        reasons.append(f"loadgen_cpu={cpu:.0f}%")
    if mem >= _cfg.abort_mem_percent:
        reasons.append(f"loadgen_mem={mem:.0f}%")

    if reasons:
        _aborted = True
        msg = "ABORT: " + "; ".join(reasons)
        logger.error(msg)
        environment.runner.quit()
