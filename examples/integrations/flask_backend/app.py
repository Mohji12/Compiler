"""
Flask backend that keeps the developer API key on the server.

  pip install flask
  pip install -e sdks/python
  set BTCCODE_API_KEY=...
  flask --app app run -p 8091
"""

from __future__ import annotations

import os

from flask import Flask, jsonify, request

from btccode import BTCCode, UnauthorizedError, ValidationError

app = Flask(__name__)


def _client() -> BTCCode:
    return BTCCode(
        api_key=os.environ.get("BTCCODE_API_KEY"),
        base_url=os.environ.get("BTCCODE_BASE_URL", "http://127.0.0.1:8000"),
    )


@app.get("/api/languages")
def languages():
    with _client() as client:
        return jsonify([lang.model_dump() for lang in client.languages()])


@app.post("/api/run")
def run():
    payload = request.get_json(force=True) or {}
    try:
        with _client() as client:
            result = client.run(
                language=payload.get("language", "python"),
                source_code=payload["source_code"],
                stdin=payload.get("stdin", ""),
                runtime_id=payload.get("runtime_id"),
            )
            return jsonify(result.model_dump())
    except KeyError:
        return jsonify({"detail": "source_code required"}), 400
    except UnauthorizedError:
        return jsonify({"detail": "Upstream auth failed"}), 401
    except ValidationError as exc:
        return jsonify({"detail": str(exc)}), 400
