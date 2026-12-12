"""Project management resource methods."""

from __future__ import annotations

from typing import Any, Callable, Optional

from btccode import models

RequestFn = Callable[..., Any]


class ProjectsAPI:
    def __init__(self, request: RequestFn):
        self._request = request

    def create(
        self,
        name: str,
        *,
        description: Optional[str] = None,
        language: Optional[str] = None,
        python_version: Optional[str] = None,
        source_code: Optional[str] = None,
    ) -> models.Project:
        body: dict[str, Any] = {"name": name}
        if description is not None:
            body["description"] = description
        if python_version is not None:
            body["python_version"] = python_version
        elif language and str(language).lower() in {"python", "python3", "py"}:
            body["python_version"] = "3.8.1"
        if source_code is not None:
            body["source_code"] = source_code
        return models.Project.model_validate(
            self._request("POST", "/api/v1/projects", json=body)
        )

    def list(self) -> models.ProjectList:
        return models.ProjectList.model_validate(self._request("GET", "/api/v1/projects"))

    def get(self, project_id: int | str) -> models.Project:
        return models.Project.model_validate(
            self._request("GET", f"/api/v1/projects/{project_id}")
        )

    def update(self, project_id: int | str, **fields: Any) -> models.Project:
        return models.Project.model_validate(
            self._request("PATCH", f"/api/v1/projects/{project_id}", json=fields)
        )

    def delete(self, project_id: int | str) -> dict[str, Any]:
        return self._request("DELETE", f"/api/v1/projects/{project_id}")

    def dependencies(self, project_id: int | str) -> models.Project:
        return models.Project.model_validate(
            self._request("GET", f"/api/v1/projects/{project_id}/dependencies")
        )
