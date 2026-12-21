"""Asynchronous btcCode Studio client (HTTPX AsyncClient)."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

import httpx

from btccode import models
from btccode._http import (
    RequestConfig,
    asleep_backoff,
    handle_response,
    map_timeout,
    resolve_api_key,
    resolve_base_url,
    retry_after_seconds,
    should_retry,
)
from btccode.compiler import _normalize_runtime_id
from btccode.config import resolve_language_id
from btccode.errors import (
    LanguageServerUnavailableError,
    PackageInstallError,
    TimeoutError as SDKTimeoutError,
    UnsupportedOperationError,
)


class AsyncBTCCode:
    """Async developer API client. Prefer for FastAPI/asyncio services."""

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: float = 60.0,
        connect_timeout: float = 10.0,
        max_retries: int = 2,
        transport: Optional[httpx.AsyncBaseTransport] = None,
        verify: bool = True,
    ) -> None:
        self._cfg = RequestConfig(
            base_url=resolve_base_url(base_url),
            api_key=resolve_api_key(api_key),
            timeout=timeout,
            connect_timeout=connect_timeout,
            max_retries=max_retries,
        )
        # TLS verification is enabled by default (verify=True).
        self._client = httpx.AsyncClient(
            timeout=self._cfg.httpx_timeout(),
            transport=transport,
            headers=self._cfg.headers(),
            verify=verify,
        )

    @property
    def base_url(self) -> str:
        return self._cfg.base_url

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "AsyncBTCCode":
        return self

    async def __aexit__(self, *args: Any) -> None:
        await self.aclose()

    async def _request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Any = None,
    ) -> Any:
        attempt = 0
        while True:
            try:
                response = await self._client.request(
                    method,
                    self._cfg.url(path),
                    json=json,
                    params=params,
                    headers=self._cfg.headers(
                        {"Content-Type": "application/json"} if json is not None else None
                    ),
                )
            except httpx.TimeoutException as exc:
                if should_retry(method, None, exc) and attempt < self._cfg.max_retries:
                    await asleep_backoff(retry_after_seconds({}, attempt))
                    attempt += 1
                    continue
                map_timeout(exc)
                raise
            except httpx.HTTPError as exc:
                if should_retry(method, None, exc) and attempt < self._cfg.max_retries:
                    await asleep_backoff(retry_after_seconds({}, attempt))
                    attempt += 1
                    continue
                raise

            if (
                should_retry(method, response.status_code, None)
                and attempt < self._cfg.max_retries
                and response.status_code >= 500
            ):
                await asleep_backoff(retry_after_seconds(response.headers, attempt))
                attempt += 1
                continue
            if (
                response.status_code == 429
                and method.upper() in {"GET", "HEAD"}
                and attempt < self._cfg.max_retries
                and (response.headers.get("retry-after") or response.headers.get("Retry-After"))
            ):
                await asleep_backoff(retry_after_seconds(response.headers, attempt))
                attempt += 1
                continue
            return handle_response(response)

    async def languages(self) -> list[models.Language]:
        data = await self._request("GET", "/api/v1/developer/languages")
        return [models.Language.model_validate(i) for i in data]

    async def runtimes(self) -> models.RuntimeCatalog:
        data = await self._request("GET", "/api/v1/developer/runtimes")
        if isinstance(data, list):
            return models.RuntimeCatalog(
                items=[models.RuntimeProfile.model_validate(i) for i in data]
            )
        return models.RuntimeCatalog.model_validate(data)

    async def health(self) -> models.HealthStatus:
        return models.HealthStatus.model_validate(await self._request("GET", "/api/v1/health"))

    async def execute(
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
        data = await self._request("POST", "/api/v1/developer/execute", json=payload)
        return models.ExecuteResult.model_validate(data)

    async def submit(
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
        data = await self._request("POST", "/api/v1/developer/submissions", json=payload)
        return models.SubmissionCreated.model_validate(data)

    async def get_submission(self, submission_id: str) -> models.ExecuteResult:
        data = await self._request("GET", f"/api/v1/developer/submissions/{submission_id}")
        return models.ExecuteResult.model_validate(data)

    async def wait_for_submission(
        self,
        submission_id: str,
        *,
        timeout: float = 30.0,
        poll_interval: float = 1.0,
    ) -> models.ExecuteResult:
        deadline = asyncio.get_event_loop().time() + timeout
        while True:
            result = await self.get_submission(submission_id)
            if result.status_id not in (1, 2) and result.status not in {"Queued", "Processing"}:
                return result
            if asyncio.get_event_loop().time() >= deadline:
                raise SDKTimeoutError(
                    f"Timed out waiting for submission {submission_id}",
                    payload=result.model_dump(),
                )
            await asyncio.sleep(poll_interval)

    async def run(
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
        if not wait:
            return await self.submit(
                source_code=source_code,
                stdin=stdin,
                language=language,
                language_id=language_id,
                runtime_id=runtime_id,
                project_id=project_id,
            )
        _ = timeout, poll_interval
        return await self.execute(
            source_code=source_code,
            stdin=stdin,
            language=language,
            language_id=language_id,
            runtime_id=runtime_id,
            project_id=project_id,
        )

    async def cancel_submission(self, submission_id: str) -> None:
        raise UnsupportedOperationError(
            "Execution cancellation is not supported by the current developer API. "
            f"Submission {submission_id} cannot be cancelled via SDK."
        )

    async def usage(self) -> models.UsageSnapshot:
        return models.UsageSnapshot.model_validate(
            await self._request("GET", "/api/v1/developer/usage")
        )

    async def get_usage(self) -> models.UsageSnapshot:
        return await self.usage()

    async def quota(self) -> models.UsageSnapshot:
        return models.UsageSnapshot.model_validate(
            await self._request("GET", "/api/v1/developer/quota")
        )

    async def search_packages(self, query: Optional[str] = None) -> models.PackageSearchResult:
        params = {"q": query} if query else None
        return models.PackageSearchResult.model_validate(
            await self._request("GET", "/api/v1/packages/search", params=params)
        )

    async def package_versions(self, name: str) -> models.PackageVersionsResult:
        return models.PackageVersionsResult.model_validate(
            await self._request("GET", f"/api/v1/packages/{name}/versions")
        )

    async def install_package(
        self, project_id: int, *, package_name: str, version: Optional[str] = None
    ) -> models.InstallJob:
        body: dict[str, Any] = {"package_name": package_name}
        if version is not None:
            body["version"] = version
        data = await self._request(
            "POST", f"/api/v1/projects/{project_id}/packages", json=body
        )
        job = models.InstallJob.model_validate(data)
        if job.status in {"failed", "blocked", "conflict", "timeout"}:
            raise PackageInstallError(
                job.message or f"Package install {job.status}",
                payload=job.model_dump(),
            )
        return job

    async def get_package_job(self, job_id: int) -> models.InstallJob:
        return models.InstallJob.model_validate(
            await self._request("GET", f"/api/v1/package-jobs/{job_id}")
        )

    async def list_project_packages(self, project_id: int) -> models.Project:
        return models.Project.model_validate(
            await self._request("GET", f"/api/v1/projects/{project_id}/packages")
        )

    async def remove_package(self, project_id: int, package_name: str) -> models.Project:
        return models.Project.model_validate(
            await self._request(
                "DELETE", f"/api/v1/projects/{project_id}/packages/{package_name}"
            )
        )

    async def create_project(self, name: str, **fields: Any) -> models.Project:
        body = {"name": name, **fields}
        return models.Project.model_validate(
            await self._request("POST", "/api/v1/projects", json=body)
        )

    async def list_projects(self) -> models.ProjectList:
        return models.ProjectList.model_validate(await self._request("GET", "/api/v1/projects"))

    async def get_project(self, project_id: int) -> models.Project:
        return models.Project.model_validate(
            await self._request("GET", f"/api/v1/projects/{project_id}")
        )

    async def update_project(self, project_id: int, **fields: Any) -> models.Project:
        return models.Project.model_validate(
            await self._request("PATCH", f"/api/v1/projects/{project_id}", json=fields)
        )

    async def delete_project(self, project_id: int) -> dict[str, Any]:
        return await self._request("DELETE", f"/api/v1/projects/{project_id}")

    async def completions(self, **kwargs: Any) -> models.CompletionResult:
        try:
            data = await self._request("POST", "/api/v1/intellisense/completions", json=kwargs)
        except Exception as exc:
            if getattr(exc, "status_code", None) in {502, 503, 504}:
                raise LanguageServerUnavailableError(str(exc), status_code=exc.status_code) from exc
            raise
        return models.CompletionResult.model_validate(data)

    async def hover(self, **kwargs: Any) -> models.HoverResult:
        return models.HoverResult.model_validate(
            await self._request("POST", "/api/v1/intellisense/hover", json=kwargs)
        )

    async def signature(self, **kwargs: Any) -> models.SignatureResult:
        return models.SignatureResult.model_validate(
            await self._request("POST", "/api/v1/intellisense/signature", json=kwargs)
        )

    async def diagnostics(self, **kwargs: Any) -> models.DiagnosticsResult:
        return models.DiagnosticsResult.model_validate(
            await self._request("POST", "/api/v1/intellisense/diagnostics", json=kwargs)
        )

    async def definition(self, **kwargs: Any) -> models.DefinitionResult:
        return models.DefinitionResult.model_validate(
            await self._request("POST", "/api/v1/intellisense/definition", json=kwargs)
        )

    async def intellisense_ticket(self, project_id: int) -> models.IntelliSenseTicket:
        return models.IntelliSenseTicket.model_validate(
            await self._request(
                "POST", "/api/v1/intellisense/ticket", json={"project_id": project_id}
            )
        )

    async def intellisense_status(self) -> dict[str, Any]:
        return await self._request("GET", "/api/v1/intellisense/status")
