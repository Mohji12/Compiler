"""Package management resource methods."""

from __future__ import annotations

import time
from typing import Any, Callable, Optional

from btccode import models
from btccode.exceptions import PackageInstallationError, RequestTimeoutError

RequestFn = Callable[..., Any]


class PackagesAPI:
    def __init__(self, request: RequestFn):
        self._request = request

    def search(self, query: Optional[str] = None) -> models.PackageSearchResult:
        params = {"q": query} if query else None
        return models.PackageSearchResult.model_validate(
            self._request("GET", "/api/v1/packages/search", params=params)
        )

    def versions(self, package: str) -> models.PackageVersionsResult:
        return models.PackageVersionsResult.model_validate(
            self._request("GET", f"/api/v1/packages/{package}/versions")
        )

    def runtime(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/packages/runtime")

    def install(
        self,
        *,
        project_id: int | str,
        package: str,
        version: Optional[str] = None,
    ) -> models.InstallJob:
        body: dict[str, Any] = {"package_name": package}
        if version is not None:
            body["version"] = version
        data = self._request(
            "POST",
            f"/api/v1/projects/{project_id}/packages",
            json=body,
        )
        job = models.InstallJob.model_validate(data)
        if job.status in {"failed", "blocked", "conflict", "timeout"}:
            raise PackageInstallationError(
                job.message or f"Package install {job.status}",
                payload=job.model_dump(),
            )
        return job

    def job(self, job_id: int) -> models.InstallJob:
        return models.InstallJob.model_validate(
            self._request("GET", f"/api/v1/package-jobs/{job_id}")
        )

    def wait_for_job(
        self,
        job_id: int,
        *,
        timeout: float = 60.0,
        poll_interval: float = 1.0,
    ) -> models.InstallJob:
        deadline = time.monotonic() + timeout
        while True:
            job = self.job(job_id)
            if job.status not in {"queued", "validating"}:
                if job.status in {"failed", "blocked", "conflict", "timeout"}:
                    raise PackageInstallationError(
                        job.message or f"Package install {job.status}",
                        payload=job.model_dump(),
                    )
                return job
            if time.monotonic() >= deadline:
                raise RequestTimeoutError(
                    f"Timed out waiting for package job {job_id}",
                    payload=job.model_dump(),
                )
            time.sleep(poll_interval)

    def list(self, project_id: int | str) -> models.Project:
        return models.Project.model_validate(
            self._request("GET", f"/api/v1/projects/{project_id}/packages")
        )

    def remove(self, project_id: int | str, package: str) -> models.Project:
        return models.Project.model_validate(
            self._request(
                "DELETE",
                f"/api/v1/projects/{project_id}/packages/{package}",
            )
        )

    def update_version(
        self,
        project_id: int | str,
        package: str,
        version: str,
    ) -> models.InstallJob:
        data = self._request(
            "POST",
            f"/api/v1/projects/{project_id}/dependencies/{package}/version",
            json={"version": version},
        )
        return models.InstallJob.model_validate(data)

    def export_requirements(self, project_id: int | str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/projects/{project_id}/requirements")
