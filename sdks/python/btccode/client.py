"""Synchronous btcCode Studio client (HTTPX) with modular resources."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from btccode import models
from btccode._http import (
    RequestConfig,
    handle_response,
    map_timeout,
    resolve_api_key,
    resolve_base_url,
    retry_after_seconds,
    should_retry,
    sleep_backoff,
)
from btccode.compiler import CompilerAPI
from btccode.config import load_config
from btccode.intellisense import IntelliSenseAPI
from btccode.languages import LanguagesAPI
from btccode.packages import PackagesAPI
from btccode.projects import ProjectsAPI
from btccode.runtimes import RuntimesAPI
from btccode.usage import UsageAPI


class BTCCode:
    """
    Synchronous developer API client.

    Example::

        from btccode import BTCCode

        client = BTCCode(
            api_key="...",
            base_url="http://127.0.0.1:8000/api/v1",  # or http://127.0.0.1:8000
        )
        print(client.execute(language="python", source_code="print(1)").output)
        print(client.packages.search("numpy").total)
    """

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: Optional[float] = None,
        connect_timeout: float = 10.0,
        max_retries: int = 2,
        transport: Optional[httpx.BaseTransport] = None,
        verify: bool = True,
    ) -> None:
        cfg = load_config(
            api_key=api_key,
            base_url=base_url,
            timeout=timeout,
            connect_timeout=connect_timeout,
            max_retries=max_retries,
        )
        self._cfg = RequestConfig(
            base_url=cfg.base_url,
            api_key=cfg.api_key,
            timeout=cfg.timeout,
            connect_timeout=cfg.connect_timeout,
            max_retries=cfg.max_retries,
        )
        # TLS verification enabled by default; do not disable in production.
        self._client = httpx.Client(
            timeout=self._cfg.httpx_timeout(),
            transport=transport,
            headers=self._cfg.headers(),
            verify=verify,
        )
        self.compiler = CompilerAPI(self._request)
        self.languages_api = LanguagesAPI(self._request)
        self.runtimes_api = RuntimesAPI(self._request)
        self.packages = PackagesAPI(self._request)
        self.projects = ProjectsAPI(self._request)
        self.intellisense = IntelliSenseAPI(self._request)
        self.usage_api = UsageAPI(self._request)
        # Backward-compatible attribute used as `client.usage.get()`
        self.usage = self.usage_api

    @property
    def base_url(self) -> str:
        return self._cfg.base_url

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "BTCCode":
        return self

    def __exit__(self, *args: Any) -> None:
        self.close()

    def _request(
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
                response = self._client.request(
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
                    sleep_backoff(retry_after_seconds({}, attempt))
                    attempt += 1
                    continue
                map_timeout(exc)
                raise
            except httpx.HTTPError as exc:
                if should_retry(method, None, exc) and attempt < self._cfg.max_retries:
                    sleep_backoff(retry_after_seconds({}, attempt))
                    attempt += 1
                    continue
                raise

            if (
                should_retry(method, response.status_code, None)
                and attempt < self._cfg.max_retries
                and response.status_code >= 500
            ):
                sleep_backoff(retry_after_seconds(response.headers, attempt))
                attempt += 1
                continue
            if (
                response.status_code == 429
                and method.upper() in {"GET", "HEAD"}
                and attempt < self._cfg.max_retries
                and (response.headers.get("retry-after") or response.headers.get("Retry-After"))
            ):
                sleep_backoff(retry_after_seconds(response.headers, attempt))
                attempt += 1
                continue
            return handle_response(response)

    # ---- Flat shortcuts (backward compatible) ----
    def languages(self) -> list[models.Language]:
        return self.languages_api.list()

    def runtimes(self) -> models.RuntimeCatalog:
        return self.runtimes_api.list()

    def health(self) -> models.HealthStatus:
        data = self._request("GET", "/api/v1/health")
        return models.HealthStatus.model_validate(data)

    def execute(self, **kwargs: Any) -> models.ExecuteResult:
        # Accept legacy language_id= and new language=
        if "language_id" in kwargs and "language" not in kwargs:
            return self.compiler.execute(
                source_code=kwargs["source_code"],
                stdin=kwargs.get("stdin", ""),
                language_id=kwargs["language_id"],
                runtime_id=kwargs.get("runtime_id"),
                project_id=kwargs.get("project_id"),
            )
        return self.compiler.execute(**kwargs)

    def submit(self, **kwargs: Any) -> models.SubmissionCreated:
        if "language_id" in kwargs and "language" not in kwargs:
            return self.compiler.submit(
                source_code=kwargs["source_code"],
                stdin=kwargs.get("stdin", ""),
                language_id=kwargs["language_id"],
                runtime_id=kwargs.get("runtime_id"),
                project_id=kwargs.get("project_id"),
            )
        return self.compiler.submit(**kwargs)

    def get_submission(self, submission_id: str) -> models.ExecuteResult:
        return self.compiler.get_submission(submission_id)

    def wait_for_submission(self, submission_id: str, **kwargs: Any) -> models.ExecuteResult:
        return self.compiler.wait_for_submission(submission_id, **kwargs)

    def run(self, **kwargs: Any) -> models.ExecuteResult | models.SubmissionCreated:
        return self.compiler.run(**kwargs)

    def cancel_submission(self, submission_id: str) -> None:
        return self.compiler.cancel_submission(submission_id)

    def search_packages(self, query: Optional[str] = None) -> models.PackageSearchResult:
        return self.packages.search(query)

    def package_versions(self, name: str) -> models.PackageVersionsResult:
        return self.packages.versions(name)

    def install_package(self, project_id: int, *, package_name: str, version: Optional[str] = None):
        return self.packages.install(project_id=project_id, package=package_name, version=version)

    def get_package_job(self, job_id: int) -> models.InstallJob:
        return self.packages.job(job_id)

    def list_project_packages(self, project_id: int) -> models.Project:
        return self.packages.list(project_id)

    def remove_package(self, project_id: int, package_name: str) -> models.Project:
        return self.packages.remove(project_id, package_name)

    def create_project(self, name: str, **kwargs: Any) -> models.Project:
        return self.projects.create(name, **kwargs)

    def list_projects(self) -> models.ProjectList:
        return self.projects.list()

    def get_project(self, project_id: int) -> models.Project:
        return self.projects.get(project_id)

    def update_project(self, project_id: int, **fields: Any) -> models.Project:
        return self.projects.update(project_id, **fields)

    def delete_project(self, project_id: int) -> dict[str, Any]:
        return self.projects.delete(project_id)

    def completions(self, **kwargs: Any) -> models.CompletionResult:
        return self.intellisense.complete(**kwargs)

    def hover(self, **kwargs: Any) -> models.HoverResult:
        return self.intellisense.hover(**kwargs)

    def signature(self, **kwargs: Any) -> models.SignatureResult:
        return self.intellisense.signature(**kwargs)

    def diagnostics(self, **kwargs: Any) -> models.DiagnosticsResult:
        return self.intellisense.diagnostics(**kwargs)

    def definition(self, **kwargs: Any) -> models.DefinitionResult:
        return self.intellisense.definition(**kwargs)

    def intellisense_ticket(self, project_id: int) -> models.IntelliSenseTicket:
        return self.intellisense.ticket(project_id)

    def intellisense_status(self) -> dict[str, Any]:
        return self.intellisense.status()

    def get_usage(self) -> models.UsageSnapshot:
        return self.usage_api.get()

    def usage_snapshot(self) -> models.UsageSnapshot:
        """Alias for get_usage (avoids clash with UsageAPI attribute)."""
        return self.get_usage()

    def quota(self) -> models.UsageSnapshot:
        return self.usage_api.quota()
