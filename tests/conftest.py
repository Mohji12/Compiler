"""
Pytest fixtures for testing the compiler backend.
"""
from typing import AsyncGenerator
from uuid import uuid4

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.db.session import SessionLocal
from app.main import app
from app.services.auth_service import create_super_admin, register_user, issue_access_token
from app.utils.base64 import encode_to_base64

# Set default fixture loop scope to avoid deprecation warning
pytest_plugins = ("pytest_asyncio",)


@pytest.fixture
def anyio_backend():
    """Backend for anyio (asyncio)."""
    return "asyncio"


@pytest.fixture(scope="function")
def anyio_backend_name():
    """Set anyio backend name."""
    return "asyncio"


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """
    Async HTTP client for testing FastAPI endpoints.

    Yields:
        AsyncClient: HTTPX async client
    """
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def auth_headers() -> dict:
    """Create a regular developer and return Authorization headers."""
    db = SessionLocal()
    try:
        user = register_user(
            db,
            email=f"dev_{uuid4().hex[:10]}@example.com",
            password="Password123!",
            full_name="Test Developer",
        )
        token = issue_access_token(user)
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


@pytest.fixture
def admin_headers() -> dict:
    """Create a Super Admin and return Authorization headers."""
    db = SessionLocal()
    try:
        admin = create_super_admin(
            db,
            email=f"admin_{uuid4().hex[:10]}@example.com",
            password="Password123!",
            full_name="Super Admin",
        )
        token = issue_access_token(admin)
        return {"Authorization": f"Bearer {token}"}
    finally:
        db.close()


@pytest.fixture
def mock_judge0_response_success():
    """Mock Judge0 successful submission response."""
    return {
        "token": "test-token-123",
        "language_id": 71,
        "source_code": encode_to_base64("print(10 + 20)"),
        "stdin": "",
        "stdout": encode_to_base64("30\n"),
        "stderr": None,
        "compile_output": None,
        "message": None,
        "status_id": 3,
        "status_description": "Accepted",
        "created_at": "2024-01-01T00:00:00Z",
        "finished_at": "2024-01-01T00:00:01Z",
        "time": 0.154,
        "memory": 3430,
    }


@pytest.fixture
def mock_judge0_response_compilation_error():
    """Mock Judge0 compilation error response."""
    return {
        "token": "test-token-456",
        "language_id": 54,
        "source_code": encode_to_base64("invalid code here"),
        "stdin": "",
        "stdout": None,
        "stderr": None,
        "compile_output": encode_to_base64("Compilation error: syntax error"),
        "message": None,
        "status_id": 6,
        "status_description": "Compilation Error",
        "created_at": "2024-01-01T00:00:00Z",
        "finished_at": "2024-01-01T00:00:01Z",
        "time": 0.05,
        "memory": 1024,
    }


@pytest.fixture
def mock_judge0_response_runtime_error():
    """Mock Judge0 runtime error response."""
    return {
        "token": "test-token-789",
        "language_id": 71,
        "source_code": encode_to_base64("1/0"),
        "stdin": "",
        "stdout": None,
        "stderr": encode_to_base64("ZeroDivisionError: division by zero"),
        "compile_output": None,
        "message": None,
        "status_id": 7,
        "status_description": "Runtime Error",
        "created_at": "2024-01-01T00:00:00Z",
        "finished_at": "2024-01-01T00:00:01Z",
        "time": 0.02,
        "memory": 2048,
    }


@pytest.fixture
def mock_judge0_response_timeout():
    """Mock Judge0 timeout response."""
    return {
        "token": "test-token-timeout",
        "language_id": 71,
        "source_code": encode_to_base64("while True: pass"),
        "stdin": "",
        "stdout": None,
        "stderr": None,
        "compile_output": None,
        "message": None,
        "status_id": 5,
        "status_description": "Time Limit Exceeded",
        "created_at": "2024-01-01T00:00:00Z",
        "finished_at": "2024-01-01T00:00:05Z",
        "time": 5.0,
        "memory": 1024,
    }


@pytest.fixture
def mock_judge0_response_processing():
    """Mock Judge0 processing response (non-terminal)."""
    return {
        "token": "test-token",
        "language_id": 71,
        "source_code": encode_to_base64("print(10 + 20)"),
        "stdin": "",
        "stdout": None,
        "stderr": None,
        "compile_output": None,
        "message": None,
        "status_id": 2,
        "status_description": "Processing",
        "created_at": "2024-01-01T00:00:00Z",
        "finished_at": None,
        "time": None,
        "memory": None,
    }


@pytest.fixture
def mock_judge0_languages():
    """Mock Judge0 languages response."""
    return [
        {"id": 71, "name": "Python (3.11.0)"},
        {"id": 54, "name": "C++ (GCC 9.4.0)"},
        {"id": 60, "name": "C (GCC 9.4.0)"},
        {"id": 62, "name": "Java (OpenJDK 17.0.1)"},
        {"id": 63, "name": "JavaScript (Node.js 18.16.0)"},
        {"id": 64, "name": "TypeScript (5.0.3)"},
        {"id": 70, "name": "Go (1.20.1)"},
        {"id": 73, "name": "Rust (1.68.0)"},
        {"id": 92, "name": "PHP (8.2.8)"},
    ]


@pytest.fixture
def mock_judge0_statuses():
    """Mock Judge0 statuses response."""
    return [
        {"id": 1, "description": "Queued"},
        {"id": 2, "description": "Processing"},
        {"id": 3, "description": "Accepted"},
        {"id": 4, "description": "Wrong Answer"},
        {"id": 5, "description": "Time Limit Exceeded"},
        {"id": 6, "description": "Compilation Error"},
        {"id": 7, "description": "Runtime Error"},
        {"id": 8, "description": "Internal Error"},
        {"id": 11, "description": "Executable Compilation Error"},
        {"id": 12, "description": "Out of Memory"},
    ]
