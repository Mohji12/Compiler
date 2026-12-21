"""Helpers for scripts/developer_api_smoke.py."""

from scripts.developer_api_smoke import pick_lang


def test_pick_lang_prefers_python3_over_python2():
    langs = [
        {"id": 70, "name": "Python (2.7.17)", "available": True},
        {"id": 71, "name": "Python (3.8.1)", "available": True},
    ]
    chosen = pick_lang(langs, "python (3.", "python")
    assert chosen is not None
    assert chosen["id"] == 71
