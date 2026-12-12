"""Python integration example for btcCode Studio SDK."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "sdks", "python"))

from btccode import BTCCode, UnauthorizedError


def main() -> None:
    if not os.environ.get("BTCCODE_API_KEY"):
        raise SystemExit("Set BTCCODE_API_KEY (never commit secrets).")

    client = BTCCode(
        api_key=os.environ["BTCCODE_API_KEY"],
        base_url=os.environ.get("BTCCODE_BASE_URL", "http://127.0.0.1:8000/api/v1"),
    )
    try:
        print("languages:", len(client.languages()))
        py = client.execute(language="python", source_code="print(10 + 20)")
        print("python:", py.status, repr(py.output), py.execution_time, py.memory_kb)
        js = client.execute(language="javascript", source_code="console.log(2+2)")
        print("javascript:", js.status, repr(js.output))
        with_stdin = client.execute(
            language="python",
            source_code="print(input())",
            stdin="hello-stdin",
        )
        print("stdin:", repr(with_stdin.output))
        submitted = client.submit(language="python", source_code="print('async-ok')")
        done = client.wait_for_submission(submitted.id, timeout=30)
        print("async:", done.status, repr(done.output))
        print("quota remaining:", client.usage.quota().daily.remaining)
        project = client.projects.create(name="python-integration-demo", language="python")
        print("project:", project.id)
        try:
            comps = client.intellisense.complete(
                project_id=project.id,
                filename="main.py",
                source_code="import math\nmath.",
                line=1,
                character=5,
            )
            print("suggestions:", [s.label for s in comps.suggestions[:8]])
        except Exception as exc:
            print("intellisense skipped:", type(exc).__name__, exc)
        finally:
            client.projects.delete(project.id)
    finally:
        client.close()


if __name__ == "__main__":
    try:
        main()
    except UnauthorizedError as exc:
        raise SystemExit(f"Auth failed: {exc}") from exc
