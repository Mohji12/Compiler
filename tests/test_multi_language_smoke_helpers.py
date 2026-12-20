"""Unit tests for Phase 15.19 smoke helpers (no live Judge0 required)."""

from scripts.multi_language_execution_smoke import (
    REQUESTED_FAMILIES,
    family_for,
    samples_for,
)


def test_family_detection_avoids_cpp_as_c():
    assert family_for("C (GCC 7.4.0)") == "c"
    assert family_for("C++ (GCC 7.4.0)") == "cpp"
    assert family_for("C# (Mono 6.6.0.161)") == "csharp"
    assert family_for("JavaScript (Node.js 12.14.0)") == "javascript"
    assert family_for("Python (3.8.1)") == "python"


def test_requested_families_have_samples():
    for fam in REQUESTED_FAMILIES:
        samples = samples_for(fam)
        assert "hello" in samples or fam == "python"
        assert samples, fam


def test_python_enhanced_samples_exist():
    samples = samples_for("python")
    for key in ("numpy", "pandas", "scipy", "sklearn", "timeout"):
        assert key in samples
        assert samples[key].get("enhanced_only") or key == "timeout"
