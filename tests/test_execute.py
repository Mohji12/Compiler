"""
Tests for execute API endpoint.
"""
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestExecuteEndpoint:
    """Tests for the execute endpoint."""

    async def test_health_check_success(self, client: AsyncClient, mock_judge0_languages):
        """Test successful health check."""
        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.get_languages = AsyncMock(return_value=mock_judge0_languages)
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.get("/api/v1/health")

        assert response.status_code == 200
        data = response.json()
        assert data["backend_status"] == "healthy"
        assert data["judge0_status"] == "healthy"
        assert data["languages_count"] == 9

    async def test_health_check_judge0_unavailable(self, client: AsyncClient):
        """Test health check when Judge0 is unavailable."""
        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.get_languages = AsyncMock(side_effect=Exception("Connection failed"))
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.get("/api/v1/health")

        assert response.status_code == 200
        data = response.json()
        assert data["backend_status"] == "healthy"
        assert data["judge0_status"] == "unhealthy"
        assert data["languages_count"] == 0

    async def test_get_languages_success(self, client: AsyncClient, mock_judge0_languages):
        """Test successful languages fetch."""
        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.get_languages = AsyncMock(return_value=mock_judge0_languages)
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.get("/api/v1/languages")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 9
        assert data[0]["id"] == 71
        assert data[0]["name"] == "Python (3.11.0)"

    async def test_get_statuses_success(self, client: AsyncClient, mock_judge0_statuses):
        """Test successful statuses fetch."""
        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.get_statuses = AsyncMock(return_value=mock_judge0_statuses)
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.get("/api/v1/statuses")

        assert response.status_code == 200
        data = response.json()
        assert len(data) == 10
        assert data[0]["id"] == 1
        assert data[0]["description"] == "Queued"

    async def test_execute_requires_auth(self, client: AsyncClient):
        response = await client.post(
            "/api/v1/execute",
            json={"language_id": 71, "source_code": "print(1)", "stdin": ""},
        )
        assert response.status_code == 401

    async def test_execute_code_success(
        self,
        client: AsyncClient,
        auth_headers: dict,
        mock_judge0_response_success,
    ):
        """Test successful code execution."""
        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.execute_code = AsyncMock(return_value={
                "token": "test-token-123",
                "status_id": 3,
                "status": "Accepted",
                "output": "30\n",
                "error": None,
                "compile_output": None,
                "execution_time": 0.154,
                "memory_kb": 3430,  # Judge0 memory already in KB
            })
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.post(
                "/api/v1/execute",
                headers=auth_headers,
                json={
                    "language_id": 71,
                    "source_code": "print(10 + 20)",
                    "stdin": ""
                }
            )

        assert response.status_code == 200
        data = response.json()
        assert data["token"] == "test-token-123"
        assert data["status_id"] == 3
        assert data["status"] == "Accepted"
        assert data["output"] == "30\n"
        assert data["execution_time"] == 0.154
        assert data["memory_kb"] == 3430

    async def test_execute_code_compilation_error(self, client: AsyncClient, auth_headers: dict):
        """Test code execution with compilation error."""
        from app.services.judge0_service import CompilationError

        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.execute_code = AsyncMock(side_effect=CompilationError("syntax error"))
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.post(
                "/api/v1/execute",
                headers=auth_headers,
                json={
                    "language_id": 54,
                    "source_code": "invalid code",
                    "stdin": ""
                }
            )

        assert response.status_code == 200
        data = response.json()
        assert data["status_id"] == 6
        assert data["status"] == "Compilation Error"
        assert "syntax error" in data["compile_output"]

    async def test_execute_code_runtime_error(self, client: AsyncClient, auth_headers: dict):
        """Test code execution with runtime error."""
        from app.services.judge0_service import RuntimeError

        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.execute_code = AsyncMock(side_effect=RuntimeError("division by zero"))
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.post(
                "/api/v1/execute",
                headers=auth_headers,
                json={
                    "language_id": 71,
                    "source_code": "1/0",
                    "stdin": ""
                }
            )

        assert response.status_code == 200
        data = response.json()
        assert data["status_id"] == 7
        assert data["status"] == "Runtime Error"
        assert "division by zero" in data["error"]

    async def test_execute_code_timeout(self, client: AsyncClient, auth_headers: dict):
        """Test code execution with timeout."""
        from app.services.judge0_service import TimeLimitError

        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.execute_code = AsyncMock(side_effect=TimeLimitError("Time limit exceeded"))
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.post(
                "/api/v1/execute",
                headers=auth_headers,
                json={
                    "language_id": 71,
                    "source_code": "while True: pass",
                    "stdin": ""
                }
            )

        assert response.status_code == 200
        data = response.json()
        assert data["status_id"] == 5
        assert data["status"] == "Time Limit Exceeded"
        assert "Time limit exceeded" in data["error"]

    async def test_submit_code_success(self, client: AsyncClient, auth_headers: dict):
        """Test successful code submission."""
        with patch("app.api.v1.router.Judge0Service") as MockService:
            mock_service = MagicMock()
            mock_service.submit_code = AsyncMock(return_value="test-token-123")
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.post(
                "/api/v1/submissions",
                headers=auth_headers,
                json={
                    "language_id": 71,
                    "source_code": "print(10 + 20)",
                    "stdin": ""
                }
            )

        assert response.status_code == 202
        data = response.json()
        assert data["token"] == "test-token-123"

    async def test_get_submission_success(self, client: AsyncClient, mock_judge0_response_success):
        """Test successful submission result retrieval."""
        with patch("app.api.v1.router.Judge0Service") as MockService:
            from app.schemas.judge0 import Judge0SubmissionResponse

            mock_submission = Judge0SubmissionResponse(**mock_judge0_response_success)
            mock_service = MagicMock()
            mock_service.get_submission = AsyncMock(return_value=mock_submission)
            mock_service.close = AsyncMock()
            MockService.return_value = mock_service

            response = await client.get("/api/v1/submissions/test-token-123")

        assert response.status_code == 200
        data = response.json()
        assert data["token"] == "test-token-123"
        assert data["status_id"] == 3
        assert data["status"] == "Accepted"
        assert data["output"] == "30\n"

    async def test_root_endpoint(self, client: AsyncClient):
        """Test root endpoint."""
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert data["docs"] == "/docs"
        assert data["health"] == "/api/v1/health"
