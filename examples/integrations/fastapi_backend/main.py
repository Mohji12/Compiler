"""
FastAPI backend that keeps the developer API key on the server.

  pip install fastapi uvicorn
  pip install -e sdks/python
  set BTCCODE_API_KEY=...
  set BTCCODE_BASE_URL=http://127.0.0.1:8000
  uvicorn main:app --reload --port 8090
"""

from __future__ import annotations

import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from btccode import BTCCode, UnauthorizedError, ValidationError

app = FastAPI(title="btcCode FastAPI Integration Example")


class RunBody(BaseModel):
    source_code: str = Field(..., min_length=1)
    language: str = "python"
    stdin: str = ""
    runtime_id: Optional[str] = None


def _client() -> BTCCode:
    return BTCCode(
        api_key=os.environ.get("BTCCODE_API_KEY"),
        base_url=os.environ.get("BTCCODE_BASE_URL", "http://127.0.0.1:8000"),
    )


@app.get("/api/languages")
def languages():
    with _client() as client:
        return [lang.model_dump() for lang in client.languages()]


@app.get("/api/runtimes")
def runtimes():
    with _client() as client:
        return client.runtimes().model_dump()


@app.post("/api/run")
def run(body: RunBody):
    try:
        with _client() as client:
            result = client.run(
                language=body.language,
                source_code=body.source_code,
                stdin=body.stdin,
                runtime_id=body.runtime_id,
            )
            return result.model_dump()
    except UnauthorizedError as exc:
        raise HTTPException(status_code=401, detail="Upstream auth failed") from exc
    except ValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
