"""Language catalog resource."""

from __future__ import annotations

from typing import Any, Callable

from btccode import models

RequestFn = Callable[..., Any]


class LanguagesAPI:
    def __init__(self, request: RequestFn):
        self._request = request

    def list(self) -> list[models.Language]:
        data = self._request("GET", "/api/v1/developer/languages")
        return [models.Language.model_validate(item) for item in data]
