"""Pinned approved packages for the Enhanced Python execution runtime.

These versions must match:
- scripts/seed_package_catalogue.py primary versions
- enhanced-python-executor/requirements-runtime.txt
- RuntimeEnvironment.preinstalled_packages for slug python-with-libs
"""

from __future__ import annotations

# Python version of the enhanced executor image (analysis venv should match major.minor).
ENHANCED_PYTHON_VERSION = "3.11.11"

# Runtime profile identifiers exposed to API / Studio / SDKs.
RUNTIME_PYTHON_STANDARD = "python-standard"
RUNTIME_PYTHON_ENHANCED = "python-enhanced"

RUNTIME_PROFILES = {
    RUNTIME_PYTHON_STANDARD: {
        "id": RUNTIME_PYTHON_STANDARD,
        "name": "Python Standard",
        "description": "Judge0 language 71 (Python 3.8.1). Stdlib only; no third-party packages.",
        "python_version": "3.8.1",
        "judge0_language_id": 71,
        "supports_packages": False,
        "cpu_time_limit_seconds": 5,
        "wall_time_limit_seconds": 10,
        "memory_limit_kb": 256000,
        "max_processes": 64,
        "max_output_bytes": 65536,
    },
    RUNTIME_PYTHON_ENHANCED: {
        "id": RUNTIME_PYTHON_ENHANCED,
        "name": "Python Enhanced",
        "description": (
            "Isolated executor with a fixed, security-reviewed package set. "
            "Trusted local testing only until production isolation review completes."
        ),
        "python_version": ENHANCED_PYTHON_VERSION,
        "judge0_language_id": None,
        "supports_packages": True,
        "cpu_time_limit_seconds": 5,
        "wall_time_limit_seconds": 15,
        "memory_limit_kb": 512000,
        "max_processes": 32,
        "max_output_bytes": 65536,
    },
}

# name -> pinned version available for Enhanced execution
APPROVED_EXECUTION_PACKAGES: dict[str, str] = {
    "numpy": "1.24.4",
    "pandas": "2.0.3",
    "scipy": "1.10.1",
    "matplotlib": "3.7.5",
    "scikit-learn": "1.3.2",
    "seaborn": "0.13.2",
    "sympy": "1.12",
    "biopython": "1.83",
    "pillow": "10.2.0",
    "requests": "2.31.0",
}


def normalize_runtime_id(value: str | None) -> str:
    if not value:
        return RUNTIME_PYTHON_STANDARD
    key = value.strip().lower().replace("_", "-")
    aliases = {
        "standard": RUNTIME_PYTHON_STANDARD,
        "python": RUNTIME_PYTHON_STANDARD,
        "python-standard": RUNTIME_PYTHON_STANDARD,
        "judge0": RUNTIME_PYTHON_STANDARD,
        "enhanced": RUNTIME_PYTHON_ENHANCED,
        "python-enhanced": RUNTIME_PYTHON_ENHANCED,
        "python-with-libs": RUNTIME_PYTHON_ENHANCED,
        "with-libs": RUNTIME_PYTHON_ENHANCED,
    }
    return aliases.get(key, key)
