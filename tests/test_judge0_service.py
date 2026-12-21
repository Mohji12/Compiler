"""
Tests for Judge0 service.
"""
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import HTTPStatusError, Response

from app.schemas.judge0 import Judge0Language, Judge0Status
from app.services.judge0_service import (
    CompilationError,
    ConnectionError,
    InvalidLanguageError,
    Judge0Service,
    QueueLimitError,
    RuntimeError,
    ServiceUnavailableError,
    TimeLimitError,
)


@pytest.fixture
def judge0_service():
    """Create a Judge0Service instance."""
    return Judge0Service()


class TestJudge0Service:
    """Tests for Judge0Service class."""

    @pytest.mark.asyncio
    async def test_get_languages_success(self, judge0_service, mock_judge0_languages):
        """Test successful language fetch."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_languages
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            languages = await judge0_service.get_languages()

        assert len(languages) == 9
        assert all(isinstance(lang, Judge0Language) for lang in languages)
        assert languages[0].id == 71
        assert languages[0].name == "Python (3.11.0)"

    @pytest.mark.asyncio
    async def test_get_languages_connection_error(self, judge0_service):
        """Test language fetch with connection error."""
        from httpx import ConnectError

        mock_client = AsyncMock()
        mock_client.get.side_effect = ConnectError("Connection failed")

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            with pytest.raises(ConnectionError):
                await judge0_service.get_languages()

    @pytest.mark.asyncio
    async def test_get_statuses_success(self, judge0_service, mock_judge0_statuses):
        """Test successful status fetch."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_statuses
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            statuses = await judge0_service.get_statuses()

        assert len(statuses) == 10
        assert all(isinstance(status, Judge0Status) for status in statuses)
        assert statuses[0].id == 1
        assert statuses[0].description == "Queued"

    @pytest.mark.asyncio
    async def test_submit_code_success(self, judge0_service):
        """Test successful code submission."""
        mock_response = MagicMock()
        mock_response.json.return_value = {"token": "test-token-123"}
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            token = await judge0_service.submit_code(
                language_id=71,
                source_code="print(10 + 20)",
                stdin=""
            )

        assert token == "test-token-123"

    @pytest.mark.asyncio
    async def test_submit_code_queue_limit(self, judge0_service):
        """Test code submission with queue limit error."""
        mock_response = MagicMock()
        mock_response.status_code = 429
        mock_response.raise_for_status.side_effect = HTTPStatusError(
            "Queue limit", request=MagicMock(), response=mock_response
        )

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            with pytest.raises(QueueLimitError):
                await judge0_service.submit_code(
                    language_id=71,
                    source_code="print(10 + 20)",
                    stdin=""
                )

    @pytest.mark.asyncio
    async def test_submit_code_invalid_language(self, judge0_service):
        """Test code submission with invalid language ID."""
        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.raise_for_status.side_effect = HTTPStatusError(
            "Invalid language", request=MagicMock(), response=mock_response
        )

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            with pytest.raises(InvalidLanguageError):
                await judge0_service.submit_code(
                    language_id=9999,
                    source_code="print(10 + 20)",
                    stdin=""
                )

    @pytest.mark.asyncio
    async def test_submit_code_invalid_language_422(self, judge0_service):
        """Judge0 may reject unknown language IDs with HTTP 422."""
        mock_response = MagicMock()
        mock_response.status_code = 422
        mock_response.raise_for_status.side_effect = HTTPStatusError(
            "Unprocessable", request=MagicMock(), response=mock_response
        )
        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        with patch.object(judge0_service, "get_client", return_value=mock_client):
            with pytest.raises(InvalidLanguageError):
                await judge0_service.submit_code(
                    language_id=999999,
                    source_code="print(1)",
                    stdin="",
                )

    @pytest.mark.asyncio
    async def test_get_submission_success(self, judge0_service, mock_judge0_response_success):
        """Test successful submission fetch."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_response_success
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            submission = await judge0_service.get_submission("test-token-123")

        assert submission.token == "test-token-123"
        assert submission.status_id == 3

    @pytest.mark.asyncio
    async def test_poll_submission_success(self, judge0_service, mock_judge0_response_success):
        """Test successful submission polling."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_response_success
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            submission = await judge0_service.poll_submission("test-token-123", timeout=1)

        assert submission.token == "test-token-123"
        assert submission.status_id == 3

    @pytest.mark.asyncio
    async def test_poll_submission_timeout(self, judge0_service, mock_judge0_response_processing):
        """Test submission polling timeout."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_response_processing
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            with pytest.raises(asyncio.TimeoutError):
                await judge0_service.poll_submission("test-token", timeout=0.1)

    @pytest.mark.asyncio
    async def test_execute_code_success(self, judge0_service, mock_judge0_response_success):
        """Test successful code execution."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_response_success
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            result = await judge0_service.execute_code(
                language_id=71,
                source_code="print(10 + 20)",
                stdin=""
            )

        assert result["token"] == "test-token-123"
        assert result["status_id"] == 3
        assert result["status"] == "Accepted"
        assert result["output"] == "30\n"
        assert result["execution_time"] == 0.154
        assert result["memory_kb"] == 3430  # Judge0 memory unit is already KB

    @pytest.mark.asyncio
    async def test_execute_code_compilation_error(
        self, judge0_service, mock_judge0_response_compilation_error
    ):
        """Test code execution with compilation error."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_response_compilation_error
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            with pytest.raises(CompilationError):
                await judge0_service.execute_code(
                    language_id=54,
                    source_code="invalid code here",
                    stdin=""
                )

    @pytest.mark.asyncio
    async def test_execute_code_runtime_error(
        self, judge0_service, mock_judge0_response_runtime_error
    ):
        """Test code execution with runtime error."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_response_runtime_error
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            with pytest.raises(RuntimeError):
                await judge0_service.execute_code(
                    language_id=71,
                    source_code="1/0",
                    stdin=""
                )

    @pytest.mark.asyncio
    async def test_execute_code_timeout(self, judge0_service, mock_judge0_response_timeout):
        """Test code execution with timeout."""
        mock_response = MagicMock()
        mock_response.json.return_value = mock_judge0_response_timeout
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            with pytest.raises(TimeLimitError):
                await judge0_service.execute_code(
                    language_id=71,
                    source_code="while True: pass",
                    stdin=""
                )

    @pytest.mark.asyncio
    async def test_check_health_success(self, judge0_service, mock_judge0_languages):
        """Test successful health check."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = mock_judge0_languages
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get.return_value = mock_response

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            is_healthy = await judge0_service.check_health()

        assert is_healthy is True

    @pytest.mark.asyncio
    async def test_check_health_failure(self, judge0_service):
        """Test health check when Judge0 is unavailable."""
        from httpx import ConnectError

        mock_client = AsyncMock()
        mock_client.get.side_effect = ConnectError("Connection failed")

        with patch.object(judge0_service, "get_client", return_value=mock_client):
            is_healthy = await judge0_service.check_health()

        assert is_healthy is False
