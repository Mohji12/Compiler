"""IntelliSense resource methods (REST; Pyright via FastAPI)."""

from __future__ import annotations

from typing import Any, Callable, Optional

from btccode import models
from btccode.exceptions import LanguageServerUnavailableError

RequestFn = Callable[..., Any]


class IntelliSenseAPI:
    def __init__(self, request: RequestFn):
        self._request = request

    def status(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/intellisense/status")

    def ticket(self, project_id: int | str) -> models.IntelliSenseTicket:
        return models.IntelliSenseTicket.model_validate(
            self._request(
                "POST",
                "/api/v1/intellisense/ticket",
                json={"project_id": int(project_id)},
            )
        )

    def complete(
        self,
        *,
        project_id: int | str,
        source_code: str,
        line: int,
        character: int,
        filename: str = "main.py",
        language: str = "python",
        trigger_character: Optional[str] = None,
        document_version: int = 1,
    ) -> models.CompletionResult:
        """Zero-based LSP line/character positions."""
        try:
            data = self._request(
                "POST",
                "/api/v1/intellisense/completions",
                json={
                    "project_id": int(project_id),
                    "source_code": source_code,
                    "line": line,
                    "character": character,
                    "filename": filename,
                    "language": language,
                    "trigger_character": trigger_character,
                    "document_version": document_version,
                },
            )
        except Exception as exc:
            if getattr(exc, "status_code", None) in {502, 503, 504}:
                raise LanguageServerUnavailableError(
                    str(exc), status_code=exc.status_code
                ) from exc
            raise
        return models.CompletionResult.model_validate(data)

    def signature(
        self,
        *,
        project_id: int | str,
        source_code: str,
        line: int,
        character: int,
        filename: str = "main.py",
        language: str = "python",
        document_version: int = 1,
    ) -> models.SignatureResult:
        data = self._request(
            "POST",
            "/api/v1/intellisense/signature",
            json={
                "project_id": int(project_id),
                "source_code": source_code,
                "line": line,
                "character": character,
                "filename": filename,
                "language": language,
                "document_version": document_version,
            },
        )
        return models.SignatureResult.model_validate(data)

    def hover(
        self,
        *,
        project_id: int | str,
        source_code: str,
        line: int,
        character: int,
        filename: str = "main.py",
        language: str = "python",
        document_version: int = 1,
    ) -> models.HoverResult:
        data = self._request(
            "POST",
            "/api/v1/intellisense/hover",
            json={
                "project_id": int(project_id),
                "source_code": source_code,
                "line": line,
                "character": character,
                "filename": filename,
                "language": language,
                "document_version": document_version,
            },
        )
        return models.HoverResult.model_validate(data)

    def diagnostics(
        self,
        *,
        project_id: int | str,
        source_code: str,
        filename: str = "main.py",
        language: str = "python",
        document_version: int = 1,
    ) -> models.DiagnosticsResult:
        data = self._request(
            "POST",
            "/api/v1/intellisense/diagnostics",
            json={
                "project_id": int(project_id),
                "source_code": source_code,
                "filename": filename,
                "language": language,
                "document_version": document_version,
            },
        )
        return models.DiagnosticsResult.model_validate(data)

    def definition(
        self,
        *,
        project_id: int | str,
        source_code: str,
        line: int,
        character: int,
        filename: str = "main.py",
        language: str = "python",
        document_version: int = 1,
    ) -> models.DefinitionResult:
        data = self._request(
            "POST",
            "/api/v1/intellisense/definition",
            json={
                "project_id": int(project_id),
                "source_code": source_code,
                "line": line,
                "character": character,
                "filename": filename,
                "language": language,
                "document_version": document_version,
            },
        )
        return models.DefinitionResult.model_validate(data)
