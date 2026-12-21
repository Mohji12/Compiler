"""Small, trusted, bounded execution payloads for load tests."""

from __future__ import annotations

from typing import Any

# language_id values are Judge0 CE common IDs used by the platform.
LANGUAGE_PAYLOADS: dict[str, dict[str, Any]] = {
    "python": {
        "language_id": 71,
        "source_code": "print(40+2)",
        "stdin": "",
        "expected_output": "42",
    },
    "python_enhanced": {
        "language_id": 71,
        "runtime_id": "python-enhanced",
        "source_code": "print(40+2)",
        "stdin": "",
        "expected_output": "42",
    },
    "python_numpy": {
        "language_id": 71,
        "runtime_id": "python-enhanced",
        "source_code": "import numpy as np\nprint(int(np.array([20,22]).sum()))",
        "stdin": "",
        "expected_output": "42",
    },
    "python_pandas": {
        "language_id": 71,
        "runtime_id": "python-enhanced",
        "source_code": "import pandas as pd\nprint(int(pd.Series([20,22]).sum()))",
        "stdin": "",
        "expected_output": "42",
    },
    "javascript": {
        "language_id": 63,
        "source_code": "console.log(40+2)",
        "stdin": "",
        "expected_output": "42",
    },
    "typescript": {
        "language_id": 74,
        "source_code": "const x: number = 40+2; console.log(x);",
        "stdin": "",
        "expected_output": "42",
    },
    "c": {
        "language_id": 50,
        "source_code": '#include <stdio.h>\nint main(){printf("42");return 0;}',
        "stdin": "",
        "expected_output": "42",
    },
    "cpp": {
        "language_id": 54,
        "source_code": '#include <iostream>\nint main(){std::cout<<42;return 0;}',
        "stdin": "",
        "expected_output": "42",
    },
    "java": {
        "language_id": 62,
        "source_code": "public class Main{public static void main(String[] a){System.out.print(42);}}",
        "stdin": "",
        "expected_output": "42",
    },
    "go": {
        "language_id": 60,
        "source_code": 'package main\nimport "fmt"\nfunc main(){fmt.Print(42)}',
        "stdin": "",
        "expected_output": "42",
    },
    "rust": {
        "language_id": 73,
        "source_code": 'fn main(){print!("42");}',
        "stdin": "",
        "expected_output": "42",
    },
    "php": {
        "language_id": 68,
        "source_code": "<?php echo 40+2;",
        "stdin": "",
        "expected_output": "42",
    },
    "ruby": {
        "language_id": 72,
        "source_code": "puts 40+2",
        "stdin": "",
        "expected_output": "42",
    },
    "csharp": {
        "language_id": 51,
        "source_code": 'using System;class M{static void Main(){Console.Write(42);}}',
        "stdin": "",
        "expected_output": "42",
    },
}


def execute_body(name: str) -> dict[str, Any]:
    p = LANGUAGE_PAYLOADS[name]
    body: dict[str, Any] = {
        "language_id": p["language_id"],
        "source_code": p["source_code"],
        "stdin": p.get("stdin", ""),
    }
    if p.get("runtime_id"):
        body["runtime_id"] = p["runtime_id"]
    return body
