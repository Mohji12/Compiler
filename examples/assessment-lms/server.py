"""
Sample university LMS — mints assessment exam sessions server-side.

Env:
  BTCCODE_API_BASE=http://127.0.0.1:8080/api/v1
  BTCCODE_API_KEY=btc_live_STAGING_ONLY
  ASSESSMENT_PUBLIC_ID=asmt_...
  CANDIDATE_ID=student-001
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
ASSESSMENT_PUBLIC_ID = os.getenv("ASSESSMENT_PUBLIC_ID", "")
CANDIDATE_ID = os.getenv("CANDIDATE_ID", "student-001")
STUDIO_ORIGIN = os.getenv("STUDIO_ORIGIN", "http://127.0.0.1:8080")

app = FastAPI(title="Assessment LMS demo")
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", response_class=HTMLResponse)
def index():
    return FileResponse(STATIC / "index.html")


@app.post("/api/exam-session")
async def exam_session():
    if not API_KEY or not ASSESSMENT_PUBLIC_ID:
        raise HTTPException(500, "Set BTCCODE_API_KEY and ASSESSMENT_PUBLIC_ID")
    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.post(
            f"{API_BASE}/assessments/sessions",
            headers={"X-API-Key": API_KEY, "Accept": "application/json"},
            json={
                "assessment_public_id": ASSESSMENT_PUBLIC_ID,
                "external_candidate_id": CANDIDATE_ID,
            },
        )
    if res.status_code >= 400:
        raise HTTPException(res.status_code, res.text)
    body = res.json()
    return {
        "session_token": body["session_token"],
        "exam_url": f"{STUDIO_ORIGIN}/exam/{body['attempt_public_id']}",
        "attempt_public_id": body["attempt_public_id"],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=5201)
