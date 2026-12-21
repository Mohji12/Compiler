"""Runtime discovery resource."""

from __future__ import annotations

from typing import Any, Callable

from btccode import models

RequestFn = Callable[..., Any]


class RuntimesAPI:
    def __init__(self, request: RequestFn):
        self._request = request

    def list(self) -> models.RuntimeCatalog:
        data = self._request("GET", "/api/v1/developer/runtimes")
        if isinstance(data, list):
            return models.RuntimeCatalog(
                items=[models.RuntimeProfile.model_validate(i) for i in data]
            )
        return models.RuntimeCatalog.model_validate(data)
