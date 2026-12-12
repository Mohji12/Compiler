"""Python SDK example — uses BTCCODE_API_KEY / BTCCODE_BASE_URL."""

from __future__ import annotations

import os
import sys

# Allow running without install when developing in-repo
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "sdks", "python"))

from btccode import BTCCode, UnauthorizedError


def main() -> None:
    if not os.environ.get("BTCCODE_API_KEY"):
        raise SystemExit("Set BTCCODE_API_KEY to a developer API key (never commit it).")

    with BTCCode() as client:
        langs = client.languages()
        print(f"languages: {len(langs)}")

        result = client.execute(language_id=71, source_code="print(2 * 21)")
        print("execute:", result.status, repr(result.output))

        submitted = client.submit(language_id=71, source_code="print('async')")
        finished = client.wait_for_submission(submitted.id, timeout=30)
        print("async:", finished.status, repr(finished.output))

        usage = client.usage()
        print("quota remaining today:", usage.daily.remaining)

        project = client.create_project(name="sdk-example")
        print("project:", project.id)
        try:
            comps = client.completions(
                project_id=project.id,
                source_code="import math\nmath.",
                line=1,
                character=5,
            )
            print("completions:", [i.label for i in comps.items[:8]])
        except Exception as exc:
            print("intellisense skipped:", exc)
        finally:
            client.delete_project(project.id)


if __name__ == "__main__":
    try:
        main()
    except UnauthorizedError as exc:
        raise SystemExit(f"Auth failed: {exc}") from exc
