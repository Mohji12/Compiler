"""Usage and quota resource methods."""

from __future__ import annotations

from typing import Any, Callable

from btccode import models

RequestFn = Callable[..., Any]


class UsageAPI:
    def __init__(self, request: RequestFn):
        self._request = request

    def __call__(self) -> models.UsageSnapshot:
        """Allow `client.usage()` as an alias for `client.usage.get()`."""
        return self.get()

    def get(self) -> models.UsageSnapshot:
        return models.UsageSnapshot.model_validate(
            self._request("GET", "/api/v1/developer/usage")
        )

    def quota(self) -> models.UsageSnapshot:
        return models.UsageSnapshot.model_validate(
            self._request("GET", "/api/v1/developer/quota")
        )
