"""
Authorized university LMS demo — generates short-lived embed sessions server-side.

Env:
  BTCCODE_API_BASE=http://127.0.0.1:8080/api/v1
  BTCCODE_API_KEY=btc_live_...   # never send to the browser
  EMBED_PUBLIC_ID=emb_...
  LMS_ORIGIN=http://127.0.0.1:5101
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

API_BASE = os.getenv("BTCCODE_API_BASE", "http://127.0.0.1:8080/api/v1").rstrip("/")
API_KEY = os.getenv("BTCCODE_API_KEY", "")
PUBLIC_ID = os.getenv("EMBED_PUBLIC_ID", "")
LMS_ORIGIN = os.getenv("LMS_ORIGIN", "http://127.0.0.1:5101")
STUDIO_ORIGIN = os.getenv("STUDIO_ORIGIN", "http://127.0.0.1:8080")

app = FastAPI(title="btcCode LMS embed demo")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/embed-session")
async def embed_session():
    if not API_KEY or not PUBLIC_ID:
        raise HTTPException(500, "Set BTCCODE_API_KEY and EMBED_PUBLIC_ID")
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.post(
            f"{API_BASE}/embed/sessions",
            headers={"X-API-Key": API_KEY, "Accept": "application/json"},
            json={
                "public_id": PUBLIC_ID,
                "origin": LMS_ORIGIN,
                "external_user_id": "student-demo-1",
            },
        )
    if res.status_code >= 400:
        raise HTTPException(res.status_code, res.text)
    body = res.json()
    return {
        "session_token": body["session_token"],
        "expires_at": body["expires_at"],
        "iframe_url": f"{STUDIO_ORIGIN}/embed/{PUBLIC_ID}",
        "studio_origin": STUDIO_ORIGIN,
        "public_id": PUBLIC_ID,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=5101)
