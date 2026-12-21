"""Write Locust results to JSON, CSV, and HTML. Never invent metrics."""

from __future__ import annotations

import csv
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


def git_commit(repo_root: Path) -> str:
    try:
        out = subprocess.check_output(
            ["git", "-c", f"safe.directory={repo_root}", "rev-parse", "--short", "HEAD"],
            cwd=str(repo_root),
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except Exception:
        return "unknown"


def collect_stats(environment: Any, meta: dict[str, Any]) -> dict[str, Any]:
    total = environment.stats.total
    entries = []
    for s in environment.stats.entries.values():
        name = s.name
        method = s.method
        entries.append(
            {
                "method": method,
                "name": name,
                "requests": s.num_requests,
                "failures": s.num_failures,
                "median_ms": s.median_response_time,
                "avg_ms": s.avg_response_time,
                "min_ms": s.min_response_time,
                "max_ms": s.max_response_time,
                "p95_ms": s.get_response_time_percentile(0.95),
                "p99_ms": s.get_response_time_percentile(0.99),
                "rps": s.total_rps,
                "fail_ratio": s.fail_ratio,
            }
        )

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "meta": meta,
        "summary": {
            "requests": total.num_requests,
            "failures": total.num_failures,
            "fail_ratio": total.fail_ratio,
            "avg_ms": total.avg_response_time,
            "median_ms": total.median_response_time,
            "p95_ms": total.get_response_time_percentile(0.95),
            "p99_ms": total.get_response_time_percentile(0.99),
            "rps": total.total_rps,
            "max_response_ms": total.max_response_time,
        },
        "entries": entries,
        "notes": [
            "API latency includes waiting on synchronous /execute when enabled.",
            "Separate code execution_time fields are only available inside execute response bodies.",
            "Target EC2 CPU/RAM are not included unless collected separately.",
        ],
    }


def write_reports(data: dict[str, Any], out_dir: Path, prefix: str) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    base = f"{prefix}_{stamp}"
    paths: dict[str, Path] = {}

    json_path = out_dir / f"{base}.json"
    json_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    paths["json"] = json_path

    csv_path = out_dir / f"{base}.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(
            fh,
            fieldnames=[
                "method",
                "name",
                "requests",
                "failures",
                "median_ms",
                "avg_ms",
                "min_ms",
                "max_ms",
                "p95_ms",
                "p99_ms",
                "rps",
                "fail_ratio",
            ],
        )
        writer.writeheader()
        for row in data.get("entries", []):
            writer.writerow(row)
    paths["csv"] = csv_path

    html_path = out_dir / f"{base}.html"
    s = data.get("summary", {})
    rows = "".join(
        f"<tr><td>{e.get('method')}</td><td>{e.get('name')}</td>"
        f"<td>{e.get('requests')}</td><td>{e.get('failures')}</td>"
        f"<td>{e.get('avg_ms')}</td><td>{e.get('median_ms')}</td>"
        f"<td>{e.get('p95_ms')}</td><td>{e.get('p99_ms')}</td>"
        f"<td>{e.get('rps')}</td><td>{e.get('fail_ratio')}</td></tr>"
        for e in data.get("entries", [])
    )
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>btcCode Load Report</title>
<style>
body{{font-family:Segoe UI,sans-serif;margin:2rem;background:#0f1419;color:#e7ecf1}}
table{{border-collapse:collapse;width:100%}} th,td{{border:1px solid #334;padding:.4rem .6rem;font-size:13px}}
th{{background:#1b2430;text-align:left}} .muted{{color:#9aa7b5}}
</style></head><body>
<h1>btcCode Studio Load Report</h1>
<p class="muted">{data.get('generated_at')}</p>
<pre>{json.dumps(data.get('meta', {}), indent=2)}</pre>
<h2>Summary</h2>
<ul>
<li>Requests: {s.get('requests')}</li>
<li>Failures: {s.get('failures')} (ratio {s.get('fail_ratio')})</li>
<li>Avg / median / p95 / p99 ms: {s.get('avg_ms')} / {s.get('median_ms')} / {s.get('p95_ms')} / {s.get('p99_ms')}</li>
<li>RPS: {s.get('rps')}</li>
</ul>
<table><thead><tr>
<th>Method</th><th>Name</th><th>Req</th><th>Fail</th><th>Avg</th><th>Med</th><th>P95</th><th>P99</th><th>RPS</th><th>Fail%</th>
</tr></thead><tbody>{rows}</tbody></table>
<p class="muted">Do not treat unexecuted stages as capacity evidence.</p>
</body></html>"""
    html_path.write_text(html, encoding="utf-8")
    paths["html"] = html_path
    return paths
