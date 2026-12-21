# Phase 18 — Coding Assessments Completion Report

**Date:** 2026-12-22  
**Project:** btcCode Studio  
**Status:** Core assessment platform implemented; **not auto-deployed**. Phase 15.23 public untrusted execution remains **NO-GO**.

---

## 1. Implementation architecture

```
Admin JWT → Question bank / Assessment builder / Assignments / Reports / Webhooks
Developer X-API-Key → Mint exam session / Pull authoritative results
Candidate X-Assessment-Session → /exam UI → draft / run(samples) / submit(hidden+visible) / finalize
                                              ↓
                                    developer_execute (existing engines + quotas)
                                              ↓
                                    compare + scoring_policy → immutable submission
```

Modules: `assessment_service`, `assessment_eval_service`, `assessment_scoring`, `assessment_webhook_service`.

---

## 2. Created / modified files

**Created:** `app/db/models/assessment.py`, `alembic/versions/d6f04a3c1e22_assessment_platform.py`, `app/schemas/assessment.py`, `app/services/assessment_*.py`, `app/api/v1/assessments.py`, `frontend/.../Assessments.jsx`, `Exam.jsx`, `assessmentApi.js`, `docs/ASSESSMENTS.md`, `examples/assessment-lms/`, `tests/test_assessment_phase18.py`, `sdks/javascript/src/assessments.ts`, this report.

**Modified:** `app/db/models/__init__.py`, `app/api/v1/router.py`, `AppRoutes.jsx`, `Sidebar.jsx`, `DeveloperLayout.jsx`.

---

## 3. Database schema / migration

Revision **`d6f04a3c1e22`** (revises `c5e93f2b0d11`). Tables: questions, versions, test_cases, assessments, question_links, assignments, attempts, drafts, submissions, test_results, activity_logs, webhook_endpoints, webhook_deliveries.

```bash
alembic upgrade head
```

Does not delete volumes or compiler tables.

---

## 4. API inventory

See [`docs/ASSESSMENTS.md`](../docs/ASSESSMENTS.md). Swagger tags: `assessments`.

---

## 5. Dashboard & candidate UI

- Admin: `/dashboard/assessments` — stats, create question (sample+hidden), publish assessment, assign candidate.
- Candidate: `/exam/:attemptPublicId#session=…` — timer, navigation, Monaco, Run vs Submit, autosave, tab-switch logging, finalize.

---

## 6. Automated evaluation workflow

1. Validate attempt + language + size  
2. Persist immutable submission (idempotency key)  
3. Execute each active test case via `developer_execute`  
4. Compare (exact / whitespace / numeric)  
5. Score per frozen policy; infra failures excluded  
6. Candidate view: only visible case details  
7. Finalize attempt → best/latest per question → percentage / pass  
8. Webhook enqueue (signed)

Function questions use trusted Python harness templates only (no admin scripts in FastAPI).

---

## 7. Scoring policy documentation

Documented in `docs/ASSESSMENTS.md` (`weighted`, `equal`, `all_or_nothing`, negative marking, best/latest selection).

---

## 8. Automated test results (executed)

| Suite | Result |
|-------|--------|
| `pytest tests/test_assessment_phase18.py` | **10 passed** (after webhook private-IP fix) |
| `pytest tests/test_embed_phase17.py` | **9 passed** (regression) |

**Not executed here:** live Judge0 evaluation E2E, EC2 deploy smoke, PDF export rendering, full async worker queue under load, SDK npm publish.

---

## 9. Sample LMS integration

`examples/assessment-lms/` (port 5201) — backend mints session; browser opens `/exam/...#session=`.

---

## 10. EC2 deployment commands (manual)

```bash
git pull
docker compose build backend frontend
docker compose run --rm backend alembic upgrade head
docker compose up -d
# smoke: open Swagger /assessments, create question, publish, mint session, load /exam
```

---

## 11. Rollback

Redeploy previous images. Prefer **leave** assessment tables in place.  
`alembic downgrade c5e93f2b0d11` drops Phase 18 tables only if explicitly required.

---

## 12. Remaining limitations / blockers

1. Phase 15.23 sandbox **NO-GO** for public untrusted traffic.  
2. Evaluation is request-inline (async status fields exist; dedicated worker pool not separate process).  
3. PDF export not implemented (CSV admin report available).  
4. Leaderboard UI / deep analytics filters partial (stats endpoint + similarity review present).  
5. Function harness currently Python-focused.  
6. DNS domain ownership for embeds unrelated; assessment relies on API-key + assignment.  
7. SDK assessment helpers added under `sdks/javascript/src/assessments.ts` — rebuild/publish not authorized.  
8. Live engine evaluation not re-verified in this pass.

---

## Acceptance mapping

| Criterion | Status |
|-----------|--------|
| Create/publish assessments | Implemented |
| Secure candidate participation | Session tokens + UI |
| Server-side timer | `ends_at` + remaining API |
| Visible/hidden cases | Implemented; hidden stripped from candidate views |
| Auto evaluation + marks | Implemented via existing engines |
| Reports | JSON + CSV admin |
| External authoritative results | API key result endpoints |
| Existing compiler/IntelliSense | Untouched core paths |
| Automated tests pass | **10 + 9 unit tests passed** |
