"""Compiler resource methods."""

from __future__ import annotations

import time
from typing import Any, Callable, Optional

from btccode import models
from btccode.config import resolve_language_id
from btccode.exceptions import RequestTimeoutError

RequestFn = Callable[..., Any]


class CompilerAPI:
    def __init__(self, request: RequestFn):
        self._request = request

    def languages(self) -> list[models.Language]:
        data = self._request("GET", "/api/v1/developer/languages")
        return [models.Language.model_validate(item) for item in data]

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
        if runtime_id:
            payload["runtime_id"] = runtime_id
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
    ) -> models.SubmissionCreated:
        lid = resolve_language_id(language, language_id)
        data = self._request(
            "POST",
            "/api/v1/developer/submissions",
            json={"language_id": lid, "source_code": source_code, "stdin": stdin},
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
