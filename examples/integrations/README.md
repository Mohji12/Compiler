# External application integration examples (Phase 15.21)

| Example | Path | Notes |
|---------|------|--------|
| FastAPI | `fastapi_backend/` | Server-side Python SDK |
| Flask | `flask_backend/` | Server-side Python SDK |
| Express | `express_backend/` | Server-side `@btccode/sdk` |
| React via backend | `react_via_backend/` | Browser talks only to your API |
| LMS | `lms_integration/` | Quota-aware grading sketch |
| Assessment | `assessment_integration/` | Pass/fail against expected output |

Set `BTCCODE_API_KEY` and optional `BTCCODE_BASE_URL` on the **server** only.
Never ship long-lived developer keys in frontend bundles.
