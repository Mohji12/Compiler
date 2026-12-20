# Phase 15.19 execution smoke (2026-12-20T20:50:11.740471+00:00)

API: `http://127.0.0.1:8080`
Judge0 healthy: True
Enhanced available: True

## Summary
```json
{
  "passed": 75,
  "failed": 12,
  "skipped": 0,
  "unsupported": 0,
  "blocked": 0
}
```

## Blockers
- none

## Cases
- [passed] api runtime=None case=invalid_language status_id=None 
- [passed] api runtime=None case=invalid_runtime status_id=None 
- [passed] api runtime=None case=invalid_submission_token status_id=None 
- [passed] api runtime=None case=execute_requires_auth status_id=None 
- [passed] Python (3.8.1) runtime=python-standard case=hello status_id=3 
- [passed] Python (3.8.1) runtime=python-standard case=arithmetic status_id=3 
- [passed] Python (3.8.1) runtime=python-standard case=stdin_single status_id=3 
- [passed] Python (3.8.1) runtime=python-standard case=stdin_multi status_id=3 
- [passed] Python (3.8.1) runtime=python-standard case=loop_if status_id=3 
- [passed] Python (3.8.1) runtime=python-standard case=function status_id=3 
- [passed] Python (3.8.1) runtime=python-standard case=syntax_error status_id=11 
- [passed] Python (3.8.1) runtime=python-standard case=runtime_error status_id=11 
- [passed] Python (3.8.1) runtime=python-standard case=empty_source status_id=None 
- [passed] Python (3.8.1) runtime=python-standard case=timeout status_id=5 
- [passed] Python (3.8.1) runtime=python-enhanced case=hello status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=arithmetic status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=stdin_single status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=stdin_multi status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=loop_if status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=function status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=syntax_error status_id=11 
- [passed] Python (3.8.1) runtime=python-enhanced case=runtime_error status_id=11 
- [passed] Python (3.8.1) runtime=python-enhanced case=empty_source status_id=None 
- [passed] Python (3.8.1) runtime=python-enhanced case=timeout status_id=5 
- [passed] Python (3.8.1) runtime=python-enhanced case=numpy status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=pandas status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=scipy status_id=3 
- [passed] Python (3.8.1) runtime=python-enhanced case=sklearn status_id=3 
- [passed] C (Clang 7.0.1) runtime=None case=hello status_id=3 
- [passed] C (Clang 7.0.1) runtime=None case=arithmetic status_id=3 
- [passed] C (Clang 7.0.1) runtime=None case=stdin_multi status_id=3 
- [passed] C (Clang 7.0.1) runtime=None case=compile_error status_id=6 
- [passed] C (Clang 7.0.1) runtime=None case=empty_source status_id=None 
- [passed] C++ (Clang 7.0.1) runtime=None case=hello status_id=3 
- [passed] C++ (Clang 7.0.1) runtime=None case=arithmetic status_id=3 
- [passed] C++ (Clang 7.0.1) runtime=None case=stdin_multi status_id=3 
- [passed] C++ (Clang 7.0.1) runtime=None case=compile_error status_id=6 
- [passed] C++ (Clang 7.0.1) runtime=None case=empty_source status_id=None 
- [failed] Java (OpenJDK 13.0.1) runtime=None case=hello status_id=6 status_id=6 not in [3]; stderr=
- [passed] Java (OpenJDK 13.0.1) runtime=None case=arithmetic status_id=3 
- [passed] Java (OpenJDK 13.0.1) runtime=None case=stdin_multi status_id=3 
- [passed] Java (OpenJDK 13.0.1) runtime=None case=compile_error status_id=6 
- [passed] Java (OpenJDK 13.0.1) runtime=None case=empty_source status_id=None 
- [passed] JavaScript (Node.js 12.14.0) runtime=None case=hello status_id=3 
- [passed] JavaScript (Node.js 12.14.0) runtime=None case=arithmetic status_id=3 
- [passed] JavaScript (Node.js 12.14.0) runtime=None case=stdin_single status_id=3 
- [passed] JavaScript (Node.js 12.14.0) runtime=None case=syntax_error status_id=11 
- [failed] JavaScript (Node.js 12.14.0) runtime=None case=runtime_error status_id=11 status_id=11 not in [7, 8, 9, 10]; stderr=/box/script.js:1
throw new Error('boom');
^

Error: boom
    at Object.<anonymous> (/box/script.js:1:7)
    at Module._compile (internal/modules/cjs/loader.js:9
- [passed] JavaScript (Node.js 12.14.0) runtime=None case=empty_source status_id=None 
- [failed] TypeScript (3.7.4) runtime=None case=hello status_id=6 status_id=6 not in [3]; stderr=
- [failed] TypeScript (3.7.4) runtime=None case=arithmetic status_id=6 status_id=6 not in [3]; stderr=
- [passed] TypeScript (3.7.4) runtime=None case=empty_source status_id=None 
- [passed] C# (Mono 6.6.0.161) runtime=None case=hello status_id=3 
- [passed] C# (Mono 6.6.0.161) runtime=None case=arithmetic status_id=3 
- [passed] C# (Mono 6.6.0.161) runtime=None case=empty_source status_id=None 
- [failed] Go (1.13.5) runtime=None case=hello status_id=6 status_id=6 not in [3]; stderr=
- [failed] Go (1.13.5) runtime=None case=arithmetic status_id=6 status_id=6 not in [3]; stderr=
- [passed] Go (1.13.5) runtime=None case=compile_error status_id=6 
- [passed] Go (1.13.5) runtime=None case=empty_source status_id=None 
- [failed] Rust (1.40.0) runtime=None case=hello status_id=6 status_id=6 not in [3]; stderr=
- [failed] Rust (1.40.0) runtime=None case=arithmetic status_id=6 status_id=6 not in [3]; stderr=
- [passed] Rust (1.40.0) runtime=None case=compile_error status_id=6 
- [passed] Rust (1.40.0) runtime=None case=empty_source status_id=None 
- [passed] PHP (7.4.1) runtime=None case=hello status_id=3 
- [passed] PHP (7.4.1) runtime=None case=arithmetic status_id=3 
- [passed] PHP (7.4.1) runtime=None case=empty_source status_id=None 
- [passed] Ruby (2.7.0) runtime=None case=hello status_id=3 
- [passed] Ruby (2.7.0) runtime=None case=arithmetic status_id=3 
- [passed] Ruby (2.7.0) runtime=None case=stdin_single status_id=3 
- [passed] Ruby (2.7.0) runtime=None case=empty_source status_id=None 
- [failed] Kotlin (1.3.70) runtime=None case=hello status_id=6 status_id=6 not in [3]; stderr=
- [failed] Kotlin (1.3.70) runtime=None case=arithmetic status_id=6 status_id=6 not in [3]; stderr=
- [passed] Kotlin (1.3.70) runtime=None case=empty_source status_id=None 
- [passed] Swift (5.2.3) runtime=None case=hello status_id=3 
- [passed] Swift (5.2.3) runtime=None case=arithmetic status_id=3 
- [passed] Swift (5.2.3) runtime=None case=empty_source status_id=None 
- [passed] Bash (5.0.0) runtime=None case=hello status_id=3 
- [passed] Bash (5.0.0) runtime=None case=arithmetic status_id=3 
- [passed] Bash (5.0.0) runtime=None case=stdin_single status_id=3 
- [passed] Bash (5.0.0) runtime=None case=empty_source status_id=None 
- [failed] R (4.0.0) runtime=None case=hello status_id=11 status_id=11 not in [3]; stderr=Fatal error: the limit on the number of open files is too low

- [failed] R (4.0.0) runtime=None case=arithmetic status_id=11 status_id=11 not in [3]; stderr=Fatal error: the limit on the number of open files is too low

- [passed] R (4.0.0) runtime=None case=empty_source status_id=None 
- [passed] SQL (SQLite 3.27.2) runtime=None case=hello status_id=3 
- [passed] SQL (SQLite 3.27.2) runtime=None case=arithmetic status_id=3 
- [passed] SQL (SQLite 3.27.2) runtime=None case=empty_source status_id=None 
- [passed] Python (3.8.1) runtime=python-standard case=async_submission_poll status_id=3 
