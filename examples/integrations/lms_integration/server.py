"""
Educational LMS sketch: teacher backend executes learner submissions with quotas.

API key and quotas stay on the LMS server — learners never see the key.
"""

from __future__ import annotations

import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from btccode import BTCCode, QuotaExhaustedError, RateLimitError

app = FastAPI(title="LMS Integration Example")


class Submission(BaseModel):
    learner_id: str
    assignment_id: str
    language: str = "python"
    source_code: str = Field(..., min_length=1)
    stdin: str = ""
    runtime_id: Optional[str] = None


@app.post("/lms/grade")
def grade(body: Submission):
    try:
        with BTCCode() as client:
            usage = client.usage()
            if usage.daily.remaining <= 0:
                raise HTTPException(status_code=429, detail="LMS daily quota exhausted")
            result = client.run(
                language=body.language,
                source_code=body.source_code,
                stdin=body.stdin,
                runtime_id=body.runtime_id,
            )
            return {
                "learner_id": body.learner_id,
                "assignment_id": body.assignment_id,
                "status": result.status,
                "output": result.output,
                "error": result.error,
                "compile_output": result.compile_output,
                "quota_remaining": client.usage().daily.remaining,
            }
    except QuotaExhaustedError as exc:
        raise HTTPException(status_code=429, detail="Upstream quota exhausted") from exc
    except RateLimitError as exc:
        raise HTTPException(status_code=429, detail="Upstream rate limited") from exc
