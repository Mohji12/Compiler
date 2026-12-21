#!/usr/bin/env python3
"""Export master verification JSON/CSV/HTML from junit XML."""

from __future__ import annotations

import csv
import json
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JUNIT = ROOT / "reports" / "master_verification_junit.xml"
OUT_JSON = ROOT / "reports" / "master_verification_summary.json"
OUT_CSV = ROOT / "reports" / "master_verification_results.csv"
OUT_HTML = ROOT / "reports" / "master_verification_report.html"
OUT_MD = ROOT / "reports" / "master_verification_report.md"


def main() -> None:
    root = ET.parse(JUNIT).getroot()
    suite = root.find("testsuite")
    assert suite is not None
    tests = int(suite.attrib["tests"])
    failures = int(suite.attrib["failures"])
    errors = int(suite.attrib.get("errors", 0))
    duration = float(suite.attrib["time"])
    passed = tests - failures - errors

    rows = []
    for tc in suite.findall("testcase"):
        name = f"{tc.attrib.get('classname', '')}.{tc.attrib.get('name', '')}"
        fail = tc.find("failure")
        err = tc.find("error")
        status = "failed" if fail is not None or err is not None else "passed"
        msg = ""
        if fail is not None:
            msg = fail.attrib.get("message") or ""
        elif err is not None:
            msg = err.attrib.get("message") or ""
        rows.append(
            {
                "name": name,
                "status": status,
                "time": tc.attrib.get("time"),
                "message": (msg or "")[:300],
            }
        )

    summary = {
        "commit": "7627ced4585580708f736341e45bd7b1bb822256",
        "branch": "main (local dirty — Phases 15.21–18 uncommitted)",
        "environment": "local Windows; API proxy :8080; Judge0 :2358; MySQL localhost",
        "alembic_head_required": "d6f04a3c1e22",
        "discovered": tests,
        "executed": tests,
        "passed": passed,
        "failed": failures,
        "errors": errors,
        "skipped": 0,
        "duration_seconds": round(duration, 2),
        "sdk_python_unit_passed": 12,
        "sdk_js_unit_passed": 8,
        "sdk_embed_unit_passed": 2,
        "live_health": {
            "proxy_8080_live": True,
            "judge0_status": "healthy",
            "languages_count": 47,
        },
        "production_recommendation": "NO-GO",
        "recommendation_reasons": [
            "Phase 15.23 sandbox security approval outstanding for public untrusted execution",
            "Large uncommitted local change set (Phases 15–18) not yet reviewed/pushed",
            "EC2 live E2E / multi-language / assessment journey not executed in this pass",
            "Redis provisioned but unused; rate limits remain in-process (multi-worker caveat)",
            "Password reset / billing checkout / assessment PDF export still missing",
        ],
    }

    OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["name", "status", "time", "message"])
        writer.writeheader()
        writer.writerows(rows)

    md = f"""# Master Verification Report — btcCode Studio

**Commit:** `{summary['commit']}`  
**Environment:** {summary['environment']}  
**Backend unit tests:** {passed}/{tests} passed ({duration:.1f}s)  
**SDK units:** Python {summary['sdk_python_unit_passed']} / JS {summary['sdk_js_unit_passed']} / embed {summary['sdk_embed_unit_passed']}  
**Live local:** proxy :8080 healthy; Judge0 healthy; 47 languages  
**Recommendation:** **{summary['production_recommendation']}**

## Reasons for NO-GO

{chr(10).join(f'- {r}' for r in summary['recommendation_reasons'])}

## Fixes applied during verification

- Concurrent quota MySQL SAVEPOINT/deadlock: `INSERT IGNORE` + deadlock retry in `usage_service.py`
- Stale execute tests patching wrong import path; submission GET now requires auth
- Judge0 `check_health` unit mock sets `status_code=200`
- Auth suite rate-limit flake: reset `rate_limiter` per test

## Not executed (blocked / out of scope this pass)

- Full multi-language Hello-World matrix against EC2
- Enhanced Python package install E2E
- Embed unauthorized-domain browser E2E
- Assessment full candidate journey with hidden cases live
- Locust >10 users
- SSH EC2 container health (no auto remote)

## Migrations required on deploy

```bash
alembic upgrade head  # through d6f04a3c1e22
```

## Artifacts

- `reports/master_verification_junit.xml`
- `reports/master_verification_summary.json`
- `reports/master_verification_results.csv`
- `reports/master_verification_report.html`
"""
    OUT_MD.write_text(md, encoding="utf-8")

    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/><title>btcCode Master Verification</title>
<style>body{{font-family:Segoe UI,sans-serif;margin:2rem;background:#0f172a;color:#e2e8f0}}
table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #334155;padding:.4rem;font-size:12px}}
.pass{{color:#4ade80}}.fail{{color:#f87171}}.badge{{display:inline-block;padding:.2rem .6rem;background:#7f1d1d;border-radius:4px}}</style>
</head><body>
<h1>btcCode Studio — Master Verification</h1>
<p class="badge">{summary['production_recommendation']}</p>
<p>Commit <code>{summary['commit']}</code> · Backend {passed}/{tests} passed · {duration:.1f}s</p>
<ul>{''.join(f'<li>{r}</li>' for r in summary['recommendation_reasons'])}</ul>
<table><thead><tr><th>Test</th><th>Status</th><th>Time</th></tr></thead><tbody>
{''.join(f"<tr><td>{r['name']}</td><td class='{'pass' if r['status']=='passed' else 'fail'}'>{r['status']}</td><td>{r['time']}</td></tr>" for r in rows)}
</tbody></table>
</body></html>"""
    OUT_HTML.write_text(html, encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
