# Coding Assessments

Phase 18 assessment platform for btcCode Studio.

**Security**

- Hidden test inputs/outputs and reference solutions are never returned on candidate APIs.
- Exam access uses short-lived `asmt_…` tokens (`X-Assessment-Session`), minted with developer `X-API-Key` on the customer backend.
- Timers are authoritative on the server (`started_at` / `ends_at`); client clock changes do not extend eligibility.
- Browser integrity signals (tab switch, fullscreen exit) are **review indicators**, not automatic misconduct findings.
- Plagiarism similarity scores require human review before any misconduct decision.
- Public untrusted execution remains subject to Phase 15.23 sandbox approval (NO-GO until approved).

## Scoring policies

| Policy | Behavior |
|--------|----------|
| `weighted` (default) | Marks proportional to passed test-case weights |
| `equal` | Equal share per scorable case |
| `all_or_nothing` | Full question marks only if all cases pass |
| `negative_marking` | Optional per-failed-case deduction after base score |

Infrastructure failures are **excluded** from scoring (neither award nor penalty).  
`submission_selection`: `best` or `latest` official submission per question when finalizing.

## Admin (JWT)

| Method | Path |
|--------|------|
| GET | `/assessments/clients/{id}/stats` |
| GET/POST | `/assessments/clients/{id}/questions` |
| PATCH | `/assessments/questions/{id}` (new version) |
| POST | `/assessments/questions/{id}/clone` \| `/archive` |
| POST | `/assessments/questions/{id}/test-cases` |
| POST | `/assessments/clients/{id}/questions/import/json` \| `/csv` |
| GET | `/assessments/clients/{id}/list` |
| POST | `/assessments/clients/{id}` |
| POST | `/assessments/{id}/publish` |
| POST | `/assessments/{id}/assignments` |
| GET | `/assessments/{id}/report/{attempt_public_id}` (+ `.csv`) |
| GET | `/assessments/{id}/similarity` |
| POST | `/assessments/clients/{id}/webhooks` |

## Developer API key

| Method | Path |
|--------|------|
| POST | `/assessments/sessions` — mint exam session |
| GET | `/assessments/results/{attempt_public_id}` |
| GET | `/assessments/batch/{assessment_public_id}/results` |

## Candidate (`X-Assessment-Session`)

| Method | Path |
|--------|------|
| GET | `/assessments/exam/me` |
| POST | `/assessments/exam/start` |
| GET | `/assessments/exam/questions/{id}` |
| POST | `/assessments/exam/draft` |
| POST | `/assessments/exam/run` — samples / custom stdin only |
| POST | `/assessments/exam/submit` — official immutable evaluation |
| POST | `/assessments/exam/finalize` |
| POST | `/assessments/exam/activity` |
| GET | `/assessments/exam/report` |

## LMS mint example (FastAPI)

```python
import httpx

async def start_exam(api_key, assessment_public_id, student_id):
    async with httpx.AsyncClient() as client:
        r = await client.post(
            "https://compiler.example/api/v1/assessments/sessions",
            headers={"X-API-Key": api_key},
            json={
                "assessment_public_id": assessment_public_id,
                "external_candidate_id": student_id,
            },
        )
        r.raise_for_status()
        body = r.json()
        return f"{body['exam_url']}#session={body['session_token']}"
```

## Webhooks

Events: `assessment_started`, `assessment_completed`, `submission_received`, `evaluation_completed`, `evaluation_failed`, `result_published`.  
Payloads are HMAC-SHA256 signed (`X-BTCCode-Signature`). Private IP targets rejected (except local http demos).

## Migration

```bash
alembic upgrade head   # includes d6f04a3c1e22_assessment_platform
```

Do not drop existing volumes.
