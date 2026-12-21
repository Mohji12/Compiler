"""Compiler / execution resource methods."""

from __future__ import annotations

import time
from typing import Any, Callable, Optional

from btccode import models
from btccode.config import RUNTIME_ALIASES, resolve_language_id
from btccode.exceptions import RequestTimeoutError, UnsupportedOperationError

RequestFn = Callable[..., Any]


def _normalize_runtime_id(runtime_id: Optional[str]) -> Optional[str]:
    if not runtime_id:
        return None
    key = str(runtime_id).strip().lower()
    return RUNTIME_ALIASES.get(key, runtime_id)


class CompilerAPI:
    def __init__(self, request: RequestFn):
        self._request = request

    def languages(self) -> list[models.Language]:
        data = self._request("GET", "/api/v1/developer/languages")
        return [models.Language.model_validate(item) for item in data]

    def runtimes(self) -> models.RuntimeCatalog:
        data = self._request("GET", "/api/v1/developer/runtimes")
        if isinstance(data, list):
            return models.RuntimeCatalog(items=[models.RuntimeProfile.model_validate(i) for i in data])
        return models.RuntimeCatalog.model_validate(data)

    def execute(
        self,
        *,
        source_code: str,
        stdin: str = "",
        language: str | int | None = None,
        language_id: int | None = None,
        runtime_id: str | None = None,
        project_id: int | None = None,
    ) -> models.ExecuteResult:
        lid = resolve_language_id(language, language_id)
        payload: dict[str, Any] = {
            "language_id": lid,
            "source_code": source_code,
            "stdin": stdin,
        }
        rid = _normalize_runtime_id(runtime_id)
        if rid:
            payload["runtime_id"] = rid
        if project_id is not None:
            payload["project_id"] = project_id
        data = self._request(
            "POST",
            "/api/v1/developer/execute",
            json=payload,
        )
        return models.ExecuteResult.model_validate(data)

    def submit(
        self,
        *,
        source_code: str,
        stdin: str = "",
        language: str | int | None = None,
        language_id: int | None = None,
        runtime_id: str | None = None,
        project_id: int | None = None,
    ) -> models.SubmissionCreated:
        lid = resolve_language_id(language, language_id)
        payload: dict[str, Any] = {
            "language_id": lid,
            "source_code": source_code,
            "stdin": stdin,
        }
        rid = _normalize_runtime_id(runtime_id)
        if rid:
            payload["runtime_id"] = rid
        if project_id is not None:
            payload["project_id"] = project_id
        data = self._request(
            "POST",
            "/api/v1/developer/submissions",
            json=payload,
        )
        return models.SubmissionCreated.model_validate(data)

    def get_submission(self, submission_id: str) -> models.ExecuteResult:
        data = self._request("GET", f"/api/v1/developer/submissions/{submission_id}")
        return models.ExecuteResult.model_validate(data)

    def wait_for_submission(
        self,
        submission_id: str,
        *,
        timeout: float = 30.0,
        poll_interval: float = 1.0,
    ) -> models.ExecuteResult:
        deadline = time.monotonic() + timeout
        while True:
            result = self.get_submission(submission_id)
            if result.status_id not in (1, 2) and result.status not in {"Queued", "Processing"}:
                return result
            if time.monotonic() >= deadline:
                raise RequestTimeoutError(
                    f"Timed out waiting for submission {submission_id}",
                    payload=result.model_dump(),
                )
            time.sleep(poll_interval)

    def run(
        self,
        *,
        source_code: str,
        language: str | int | None = None,
        language_id: int | None = None,
        stdin: str = "",
        runtime_id: str | None = None,
        project_id: int | None = None,
        wait: bool = True,
        timeout: float = 60.0,
        poll_interval: float = 1.0,
    ) -> models.ExecuteResult | models.SubmissionCreated:
        """
        High-level execution helper.

        When wait=True (default): uses synchronous /execute when possible.
        When wait=False: creates an async submission and returns SubmissionCreated.
        """
        if not wait:
            return self.submit(
                source_code=source_code,
                stdin=stdin,
                language=language,
                language_id=language_id,
                runtime_id=runtime_id,
                project_id=project_id,
            )
        # Prefer sync execute (single round-trip, no duplicate charge via submit+poll).
        _ = timeout, poll_interval  # reserved for future submit+poll path
        return self.execute(
            source_code=source_code,
            stdin=stdin,
            language=language,
            language_id=language_id,
            runtime_id=runtime_id,
            project_id=project_id,
        )

    def cancel_submission(self, submission_id: str) -> None:
        """Cancellation is not exposed by the developer API; raise clearly."""
        raise UnsupportedOperationError(
            "Execution cancellation is not supported by the current developer API. "
            f"Submission {submission_id} cannot be cancelled via SDK."
        )
