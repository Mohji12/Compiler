"""Lightweight Python SDK for the btcCode Studio public API."""

from __future__ import annotations

from typing import Any, Optional

import requests


class BtcCodeClient:
    """
    External developer client authenticated with X-API-Key.

    Credentials are never hardcoded — pass api_key via constructor or env.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        timeout: float = 60.0,
        session: Optional[requests.Session] = None,
    ) -> None:
        if not api_key:
            raise ValueError("api_key is required")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout
        self._session = session or requests.Session()

    def _headers(self) -> dict[str, str]:
        return {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        response = self._session.request(
            method,
            self._url(path),
            headers=self._headers(),
            timeout=self.timeout,
            **kwargs,
        )
        if response.status_code >= 400:
            detail = response.text
            try:
                detail = response.json()
            except Exception:
                pass
            raise RuntimeError(f"API error {response.status_code}: {detail}")
        if response.status_code == 204 or not response.content:
            return None
        return response.json()

    # ---- Compiler ----
    def languages(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/v1/developer/languages")

    def execute(
        self,
        *,
        language_id: int,
        source_code: str,
        stdin: str = "",
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/developer/execute",
            json={
                "language_id": language_id,
                "source_code": source_code,
                "stdin": stdin,
            },
        )

    def submit(
        self,
        *,
        language_id: int,
        source_code: str,
        stdin: str = "",
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/developer/submissions",
            json={
                "language_id": language_id,
                "source_code": source_code,
                "stdin": stdin,
            },
        )

    def get_submission(self, submission_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/developer/submissions/{submission_id}")

    def usage(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/developer/usage")

    # ---- Packages / projects ----
    def search_packages(self, query: Optional[str] = None) -> dict[str, Any]:
        params = {"q": query} if query else None
        return self._request("GET", "/api/v1/packages/search", params=params)

    def package_versions(self, name: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/packages/{name}/versions")

    def create_project(self, name: str, **kwargs: Any) -> dict[str, Any]:
        body = {"name": name, **kwargs}
        return self._request("POST", "/api/v1/projects", json=body)

    def list_projects(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/projects")

    def get_project(self, project_id: int) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/projects/{project_id}")

    def delete_project(self, project_id: int) -> dict[str, Any]:
        return self._request("DELETE", f"/api/v1/projects/{project_id}")

    def project_packages(self, project_id: int) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/projects/{project_id}/packages")

    def add_package(
        self,
        project_id: int,
        *,
        package_name: str,
        version: Optional[str] = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"package_name": package_name}
        if version:
            body["version"] = version
        return self._request(
            "POST",
            f"/api/v1/projects/{project_id}/packages",
            json=body,
        )

    def remove_package(self, project_id: int, package_name: str) -> dict[str, Any]:
        return self._request(
            "DELETE",
            f"/api/v1/projects/{project_id}/packages/{package_name}",
        )

    def package_job(self, job_id: int) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/package-jobs/{job_id}")

    # ---- IntelliSense ----
    def completions(
        self,
        *,
        project_id: int,
        source_code: str,
        line: int,
        character: int,
        filename: str = "main.py",
        **kwargs: Any,
    ) -> dict[str, Any]:
        body = {
            "project_id": project_id,
            "source_code": source_code,
            "line": line,
            "character": character,
            "filename": filename,
            "language": "python",
            **kwargs,
        }
        return self._request("POST", "/api/v1/intellisense/completions", json=body)

    def hover(
        self,
        *,
        project_id: int,
        source_code: str,
        line: int,
        character: int,
        **kwargs: Any,
    ) -> dict[str, Any]:
        body = {
            "project_id": project_id,
            "source_code": source_code,
            "line": line,
            "character": character,
            "language": "python",
            **kwargs,
        }
        return self._request("POST", "/api/v1/intellisense/hover", json=body)

    def signature(
        self,
        *,
        project_id: int,
        source_code: str,
        line: int,
        character: int,
        **kwargs: Any,
    ) -> dict[str, Any]:
        body = {
            "project_id": project_id,
            "source_code": source_code,
            "line": line,
            "character": character,
            "language": "python",
            **kwargs,
        }
        return self._request("POST", "/api/v1/intellisense/signature", json=body)

    def diagnostics(
        self,
        *,
        project_id: int,
        source_code: str,
        **kwargs: Any,
    ) -> dict[str, Any]:
        body = {
            "project_id": project_id,
            "source_code": source_code,
            "language": "python",
            **kwargs,
        }
        return self._request("POST", "/api/v1/intellisense/diagnostics", json=body)

    def intellisense_ticket(self, project_id: int) -> dict[str, Any]:
        return self._request(
            "POST",
            "/api/v1/intellisense/ticket",
            json={"project_id": project_id},
        )
