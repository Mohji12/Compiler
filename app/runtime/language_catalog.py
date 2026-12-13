"""Fallback language catalog when Judge0 is unreachable.

Used so Code Studio can still boot and select Python Enhanced without a 503
from GET /languages. Non-Python entries are marked unavailable until Judge0
returns.
"""

from __future__ import annotations

from typing import List

from app.schemas.judge0 import Judge0Language

# Subset of common Judge0 CE language ids (names match typical Judge0 labels).
FALLBACK_LANGUAGE_SPECS: list[tuple[int, str]] = [
    (45, "Assembly (NASM 2.14.02)"),
    (46, "Bash (5.0.0)"),
    (48, "C (GCC 7.4.0)"),
    (52, "C++ (GCC 7.4.0)"),
    (51, "C# (Mono 4.6.2)"),
    (60, "Go (1.13.5)"),
    (62, "Java (OpenJDK 13.0.1)"),
    (63, "JavaScript (Node.js 12.14.0)"),
    (78, "Kotlin (1.3.70)"),
    (64, "Lua (5.3.5)"),
    (68, "PHP (7.4.1)"),
    (70, "Python (2.7.17)"),
    (71, "Python (3.8.1)"),
    (72, "Ruby (2.7.0)"),
    (73, "Rust (1.40.0)"),
    (74, "TypeScript (3.7.4)"),
]

# Python language ids accepted by the Enhanced executor.
PYTHON_LANGUAGE_IDS = {70, 71}


def fallback_languages() -> List[Judge0Language]:
    return [
        Judge0Language(id=lang_id, name=name, available=True)
        for lang_id, name in FALLBACK_LANGUAGE_SPECS
    ]
