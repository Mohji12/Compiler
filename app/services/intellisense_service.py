"""One-shot Pyright LSP requests for the public IntelliSense REST API."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any, AsyncIterator, Optional
from urllib.parse import unquote, urlparse

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.models import Client, User
from app.logger import logger
from app.services import lsp_service
from app.services.package_service import _get_owned_project
from app.services.usage_service import reserve_feature_quota

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def sanitize_docs(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    cleaned = _HTML_TAG_RE.sub("", text)
    return cleaned.replace("\x00", "")[:8000]


def _doc_to_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str):
        return sanitize_docs(value)
    if isinstance(value, dict):
        return sanitize_docs(value.get("value") or str(value))
    if isinstance(value, list):
        parts = [_doc_to_str(v) for v in value]
        return sanitize_docs("\n".join(p for p in parts if p))
    return sanitize_docs(str(value))


def _uri_for(workspace: Path, filename: str) -> str:
    safe = filename.replace("\\", "/").lstrip("/")
    if ".." in safe.split("/"):
        raise HTTPException(status_code=400, detail="Invalid filename")
    path = (workspace / safe).resolve()
    if not str(path).startswith(str(workspace.resolve())):
        raise HTTPException(status_code=400, detail="Filename escapes workspace")
    return path.as_uri()


def _charge(db: Session, client: Optional[Client], feature: str) -> None:
    if client is not None:
        reserve_feature_quota(db, client, feature=feature)  # type: ignore[arg-type]


async def _rpc(
    session: lsp_service.LspSession,
    reader: lsp_service.LspFrameReader,
    method: str,
    params: dict[str, Any] | None = None,
    *,
    expect_result: bool = True,
    timeout: float = 12.0,
) -> Any:
    payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        payload["params"] = params
    req_id = None
    if expect_result:
        session_counter = getattr(session, "_rpc_id", 0) + 1
        setattr(session, "_rpc_id", session_counter)
        req_id = session_counter
        payload["id"] = req_id

    assert session.process.stdin is not None
    session.process.stdin.write(lsp_service.encode_lsp_message(payload))
    await session.process.stdin.drain()

    if not expect_result:
        return None

    deadline = asyncio.get_event_loop().time() + timeout
    while True:
        remaining = deadline - asyncio.get_event_loop().time()
        if remaining <= 0:
            raise HTTPException(status_code=504, detail="Language server request timed out")
        message = await asyncio.wait_for(reader.read_message(), timeout=remaining)
        if message is None:
            raise HTTPException(status_code=503, detail="Language server disconnected")
        # Answer server→client requests so Pyright cannot stall mid-completion.
        method = message.get("method")
        msg_id = message.get("id")
        if (
            isinstance(method, str)
            and msg_id is not None
            and "result" not in message
            and "error" not in message
        ):
            result: Any = None
            if method == "workspace/configuration":
                items = (message.get("params") or {}).get("items") or []
                result = [
                    lsp_service.configuration_item_result(
                        item if isinstance(item, dict) else {},
                        extra_paths=lsp_service.extra_paths_for_workspace(
                            session.workspace
                        ),
                        python_path=lsp_service.analysis_interpreter_path(),
                    )
                    for item in items
                ]
            elif method == "workspace/workspaceFolders":
                result = [
                    {
                        "uri": session.workspace.as_uri(),
                        "name": session.workspace.name,
                    }
                ]
            session.process.stdin.write(
                lsp_service.encode_lsp_message(
                    {"jsonrpc": "2.0", "id": msg_id, "result": result}
                )
            )
            await session.process.stdin.drain()
            continue
        if message.get("id") == req_id:
            if "error" in message:
                err = message["error"]
                raise HTTPException(
                    status_code=502,
                    detail=f"Language server error: {err.get('message', err)}",
                )
            return message.get("result")


async def _collect_diagnostics(
    reader: lsp_service.LspFrameReader,
    *,
    uri: str,
    timeout: float = 4.0,
) -> list[dict[str, Any]]:
    diagnostics: list[dict[str, Any]] = []
    deadline = asyncio.get_event_loop().time() + timeout
    while True:
        remaining = deadline - asyncio.get_event_loop().time()
        if remaining <= 0:
            break
        try:
            message = await asyncio.wait_for(reader.read_message(), timeout=min(remaining, 0.5))
        except asyncio.TimeoutError:
            continue
        if message is None:
            break
        if message.get("method") == "textDocument/publishDiagnostics":
            params = message.get("params") or {}
            if params.get("uri") == uri:
                diagnostics = params.get("diagnostics") or []
                break
    return diagnostics


async def _with_document(
    db: Session,
    user: User,
    payload: dict[str, Any],
) -> AsyncIterator[tuple[lsp_service.LspSession, lsp_service.LspFrameReader, str]]:
    language = (payload.get("language") or "python").lower()
    if language not in {"python", "py"}:
        raise HTTPException(status_code=400, detail="Only Python IntelliSense is supported")
    source_code = payload["source_code"]
    if len(source_code.encode("utf-8")) > lsp_service.MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="Source code exceeds maximum document size")

    # Enforce project ownership on REST IntelliSense (same gate as LSP tickets).
    _get_owned_project(db, user=user, project_id=int(payload["project_id"]))

    session = await lsp_service.start_session(user_id=user.id, project_id=payload["project_id"])
    reader = lsp_service.LspFrameReader(session.process.stdout)
    uri = _uri_for(session.workspace, payload.get("filename") or "main.py")
    try:
        await _rpc(
            session,
            reader,
            "initialize",
            {
                "processId": None,
                "rootUri": session.workspace.as_uri(),
                "capabilities": {
                    "textDocument": {
                        "completion": {
                            "completionItem": {
                                "documentationFormat": ["markdown", "plaintext"]
                            }
                        },
                        "hover": {"contentFormat": ["markdown", "plaintext"]},
                        "signatureHelp": {},
                        "publishDiagnostics": {},
                    }
                },
                "workspaceFolders": [
                    {"uri": session.workspace.as_uri(), "name": session.workspace.name}
                ],
            },
        )
        await _rpc(session, reader, "initialized", {}, expect_result=False)
        await _rpc(
            session,
            reader,
            "textDocument/didOpen",
            {
                "textDocument": {
                    "uri": uri,
                    "languageId": "python",
                    "version": payload.get("document_version") or 1,
                    "text": source_code,
                }
            },
            expect_result=False,
        )
        yield session, reader, uri
    finally:
        try:
            await _rpc(session, reader, "shutdown", None)
            await _rpc(session, reader, "exit", None, expect_result=False)
        except Exception as exc:
            logger.debug("IntelliSense shutdown: %s", exc)
        await lsp_service.stop_session(session.session_id)


async def completions(
    db: Session,
    *,
    user: User,
    client: Optional[Client],
    payload: dict[str, Any],
) -> dict[str, Any]:
    _charge(db, client, "intellisense")
    items: list[dict[str, Any]] = []
    incomplete = False
    async for session, reader, uri in _with_document(db, user, payload):
        result = await _rpc(
            session,
            reader,
            "textDocument/completion",
            {
                "textDocument": {"uri": uri},
                "position": {"line": payload["line"], "character": payload["character"]},
                "context": {
                    "triggerKind": 2 if payload.get("trigger_character") else 1,
                    "triggerCharacter": payload.get("trigger_character"),
                },
            },
        )
        raw_items = result.get("items", result) if isinstance(result, dict) else (result or [])
        incomplete = bool(isinstance(result, dict) and result.get("isIncomplete"))
        for item in raw_items or []:
            items.append(
                {
                    "label": item.get("label"),
                    "kind": item.get("kind"),
                    "detail": sanitize_docs(item.get("detail")),
                    "documentation": _doc_to_str(item.get("documentation")),
                    "insert_text": item.get("insertText") or item.get("label"),
                }
            )
    return {"items": items, "is_incomplete": incomplete}


async def hover(
    db: Session,
    *,
    user: User,
    client: Optional[Client],
    payload: dict[str, Any],
) -> dict[str, Any]:
    _charge(db, client, "intellisense")
    async for session, reader, uri in _with_document(db, user, payload):
        result = await _rpc(
            session,
            reader,
            "textDocument/hover",
            {
                "textDocument": {"uri": uri},
                "position": {"line": payload["line"], "character": payload["character"]},
            },
        )
        if not result:
            return {"contents": None, "range": None}
        return {
            "contents": _doc_to_str(result.get("contents")),
            "range": result.get("range"),
        }
    return {"contents": None, "range": None}


async def signature_help(
    db: Session,
    *,
    user: User,
    client: Optional[Client],
    payload: dict[str, Any],
) -> dict[str, Any]:
    _charge(db, client, "intellisense")
    async for session, reader, uri in _with_document(db, user, payload):
        result = await _rpc(
            session,
            reader,
            "textDocument/signatureHelp",
            {
                "textDocument": {"uri": uri},
                "position": {"line": payload["line"], "character": payload["character"]},
            },
        )
        if not result:
            return {"signatures": [], "active_signature": 0, "active_parameter": 0}
        signatures = []
        for sig in result.get("signatures") or []:
            signatures.append(
                {
                    "label": sig.get("label") or "",
                    "documentation": _doc_to_str(sig.get("documentation")),
                    "parameters": [
                        {
                            "label": (
                                p.get("label")
                                if isinstance(p.get("label"), str)
                                else str(p.get("label"))
                            ),
                            "documentation": _doc_to_str(p.get("documentation")),
                        }
                        for p in (sig.get("parameters") or [])
                    ],
                }
            )
        return {
            "signatures": signatures,
            "active_signature": result.get("activeSignature") or 0,
            "active_parameter": result.get("activeParameter") or 0,
        }
    return {"signatures": [], "active_signature": 0, "active_parameter": 0}


async def diagnostics(
    db: Session,
    *,
    user: User,
    client: Optional[Client],
    payload: dict[str, Any],
) -> dict[str, Any]:
    _charge(db, client, "intellisense")
    async for session, reader, uri in _with_document(db, user, payload):
        raw = await _collect_diagnostics(reader, uri=uri, timeout=4.0)
        items = []
        for d in raw:
            rng = d.get("range") or {}
            start = rng.get("start") or {}
            end = rng.get("end") or {}
            items.append(
                {
                    "severity": d.get("severity") or 1,
                    "message": sanitize_docs(d.get("message")) or "",
                    "line": (start.get("line") or 0) + 1,
                    "column": (start.get("character") or 0) + 1,
                    "end_line": (end.get("line") or 0) + 1,
                    "end_column": (end.get("character") or 0) + 1,
                    "source": d.get("source") or "pyright",
                    "code": str(d.get("code")) if d.get("code") is not None else None,
                }
            )
        return {"diagnostics": items}
    return {"diagnostics": []}


async def definition(
    db: Session,
    *,
    user: User,
    client: Optional[Client],
    payload: dict[str, Any],
) -> dict[str, Any]:
    _charge(db, client, "intellisense")
    workspace = lsp_service.workspace_for(user.id, payload["project_id"])
    async for session, reader, uri in _with_document(db, user, payload):
        result = await _rpc(
            session,
            reader,
            "textDocument/definition",
            {
                "textDocument": {"uri": uri},
                "position": {"line": payload["line"], "character": payload["character"]},
            },
        )
        locations = []
        raw = result if isinstance(result, list) else ([result] if result else [])
        for loc in raw:
            if not loc:
                continue
            target = loc.get("targetUri") or loc.get("uri")
            rng = loc.get("targetRange") or loc.get("range") or {}
            start = rng.get("start") or {}
            end = rng.get("end") or {}
            if not target:
                continue
            parsed = urlparse(target)
            path = unquote(parsed.path)
            if path.startswith("/") and len(path) > 2 and path[2] == ":":
                path = path[1:]
            try:
                resolved = str(Path(path).resolve())
            except Exception:
                continue
            if not resolved.startswith(str(workspace.resolve())):
                continue
            locations.append(
                {
                    "uri": target,
                    "line": start.get("line") or 0,
                    "character": start.get("character") or 0,
                    "end_line": end.get("line"),
                    "end_character": end.get("character"),
                }
            )
        return {"locations": locations}
    return {"locations": []}


def issue_api_ticket(
    db: Session,
    *,
    user: User,
    client: Optional[Client],
    project_id: int,
) -> dict:
    if client is not None:
        reserve_feature_quota(db, client, feature="lsp_session")
    ticket = lsp_service.issue_ticket(db, user=user, project_id=project_id)
    ticket["ws_path"] = "/api/v1/intellisense/ws"
    return ticket
