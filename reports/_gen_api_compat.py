"""Generate Phase 12 API compatibility report from OpenAPI snapshot."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPENAPI = ROOT / "data" / "openapi-snapshot.json"
OUT = ROOT / "reports" / "api_compatibility_phase12.md"

TARGETS = {
    "Compiler": [
        ("GET", "/api/v1/developer/languages"),
        ("POST", "/api/v1/developer/execute"),
        ("POST", "/api/v1/developer/submissions"),
        ("GET", "/api/v1/developer/submissions/{submission_id}"),
        ("GET", "/api/v1/languages"),
        ("POST", "/api/v1/execute"),
        ("POST", "/api/v1/submissions"),
        ("GET", "/api/v1/submissions/{token}"),
        ("GET", "/api/v1/statuses"),
    ],
    "Projects": [
        ("POST", "/api/v1/projects"),
        ("GET", "/api/v1/projects"),
        ("GET", "/api/v1/projects/{project_id}"),
        ("PATCH", "/api/v1/projects/{project_id}"),
        ("DELETE", "/api/v1/projects/{project_id}"),
    ],
    "Packages": [
        ("GET", "/api/v1/packages/search"),
        ("GET", "/api/v1/packages/{package_name}"),
        ("GET", "/api/v1/packages/{package_name}/versions"),
        ("GET", "/api/v1/packages/runtime"),
        ("GET", "/api/v1/projects/{project_id}/packages"),
        ("POST", "/api/v1/projects/{project_id}/packages"),
        ("DELETE", "/api/v1/projects/{project_id}/packages/{package_name}"),
        ("POST", "/api/v1/projects/{project_id}/dependencies/install"),
        ("POST", "/api/v1/projects/{project_id}/dependencies/{package_name}/version"),
        ("DELETE", "/api/v1/projects/{project_id}/dependencies/{package_name}"),
        ("GET", "/api/v1/package-jobs/{job_id}"),
        ("GET", "/api/v1/projects/{project_id}/install-jobs/{job_id}"),
        ("GET", "/api/v1/projects/{project_id}/requirements"),
        ("GET", "/api/v1/projects/{project_id}/requirements.txt"),
    ],
    "IntelliSense": [
        ("GET", "/api/v1/intellisense/status"),
        ("POST", "/api/v1/intellisense/ticket"),
        ("POST", "/api/v1/intellisense/completions"),
        ("POST", "/api/v1/intellisense/hover"),
        ("POST", "/api/v1/intellisense/signature"),
        ("POST", "/api/v1/intellisense/diagnostics"),
        ("POST", "/api/v1/intellisense/definition"),
        ("GET", "/api/v1/lsp/status"),
        ("POST", "/api/v1/lsp/ticket"),
        ("POST", "/api/v1/lsp/projects/{project_id}/refresh"),
    ],
    "Usage": [
        ("GET", "/api/v1/developer/usage"),
        ("GET", "/api/v1/developer/quota"),
    ],
}

MISSING_PLANNED = [
    "POST /api/v1/intellisense/code-actions (not present)",
    "Dedicated package storage usage endpoint (not present; usage snapshot has package_ops counters)",
    "Browser scoped short-lived API token issuer endpoint (not present; JWT + tickets only)",
    "Language execute by name endpoint (SDK maps names client-side to language_id)",
]


def main() -> None:
    data = json.loads(OPENAPI.read_text(encoding="utf-8"))
    paths = data.get("paths", {})
    lines = [
        "# Phase 12 — API Compatibility Report",
        "",
        "Source: `data/openapi-snapshot.json` (captured from local FastAPI OpenAPI).",
        "",
        "Auth notes:",
        "- `/api/v1/developer/*` requires `X-API-Key`.",
        "- Packages / projects / IntelliSense accept JWT **or** `X-API-Key`.",
        "- Studio `/api/v1/execute` and `/api/v1/submissions` require JWT.",
        "- WebSocket IntelliSense uses short-lived ticket query param (not permanent keys).",
        "",
    ]
    implemented = 0
    missing = 0
    for section, items in TARGETS.items():
        lines.append(f"## {section}")
        lines.append("")
        lines.append("| Method | Path | Present | SDK mapping |")
        lines.append("|--------|------|---------|-------------|")
        for method, path in items:
            present = path in paths and method.lower() in paths[path]
            if present:
                implemented += 1
                status = "YES"
            else:
                missing += 1
                status = "NO"
            sdk = "yes" if present else "n/a"
            lines.append(f"| `{method}` | `{path}` | **{status}** | {sdk} |")
        lines.append("")

    lines.append("## Planned / missing endpoints")
    lines.append("")
    for item in MISSING_PLANNED:
        lines.append(f"- {item}")
    lines.append("")
    lines.append(f"**Summary:** {implemented} target endpoints present, {missing} missing from checklist.")
    lines.append("")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT} ({implemented} present, {missing} missing)")


if __name__ == "__main__":
    main()
