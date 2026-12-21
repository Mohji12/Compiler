"""
Judge0 API service for code execution.
Handles communication with the Judge0 API using HTTPX async client.
"""
import asyncio
from typing import List, Optional

import httpx

from app.config import settings
from app.logger import logger
from app.schemas.judge0 import (
    Judge0Language,
    Judge0Status,
    Judge0SubmissionRequest,
    Judge0SubmissionResponse,
    TERMINAL_STATUSES,
)
from app.utils.base64 import decode_from_base64, encode_to_base64, safe_decode_from_base64


class Judge0ServiceError(Exception):
    """Base exception for Judge0 service errors."""
    pass


class ConnectionError(Judge0ServiceError):
    """Raised when connection to Judge0 fails."""
    pass


class QueueLimitError(Judge0ServiceError):
    """Raised when Judge0 queue limit is reached."""
    pass


class ServiceUnavailableError(Judge0ServiceError):
    """Raised when Judge0 service is unavailable."""
    pass


class InvalidLanguageError(Judge0ServiceError):
    """Raised when an invalid language ID is provided."""
    pass


class CompilationError(Judge0ServiceError):
    """Raised when code compilation fails."""
    pass


def is_compilation_time_limit_message(*parts: Optional[str]) -> bool:
    """Judge0 reports compile sandbox timeouts as status_id=6 with this message."""
    blob = " ".join(p or "" for p in parts).lower()
    return (
        "compilation time limit" in blob
        or "compile time limit" in blob
        or "compiler time limit" in blob
    )


class RuntimeError(Judge0ServiceError):
    """Raised when code execution fails at runtime."""
    pass


class TimeLimitError(Judge0ServiceError):
    """Raised when code execution exceeds time limit."""
    pass


class Judge0Service:
    """Service for interacting with Judge0 API."""

    def __init__(self):
        """Initialize Judge0 service with configuration."""
        self.base_url = settings.judge0_url.rstrip("/")
        self.api_key = settings.judge0_api_key
        self.timeout = httpx.Timeout(30.0)
        self._client: Optional[httpx.AsyncClient] = None

    async def get_client(self) -> httpx.AsyncClient:
        """Get or create HTTPX async client."""
        if self._client is None:
            headers = {}
            if self.api_key:
                headers["X-Auth-Token"] = self.api_key
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=headers,
                timeout=self.timeout
            )
        return self._client

    async def close(self):
        """Close the HTTPX client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def get_languages(self) -> List[Judge0Language]:
        """
        Fetch supported programming languages from Judge0.

        Returns:
            List of supported languages

        Raises:
            ConnectionError: If connection to Judge0 fails
            ServiceUnavailableError: If Judge0 service is unavailable
        """
        try:
            client = await self.get_client()
            response = await client.get("/languages")
            response.raise_for_status()
            data = response.json()
            return [Judge0Language(**lang) for lang in data]
        except httpx.ConnectError as e:
            logger.error(f"Failed to connect to Judge0: {e}")
            raise ConnectionError(f"Failed to connect to Judge0: {e}")
        except httpx.HTTPStatusError as e:
            logger.error(f"Judge0 returned error status: {e.response.status_code}")
            if e.response.status_code >= 500:
                raise ServiceUnavailableError("Judge0 service unavailable")
            raise Judge0ServiceError(f"Judge0 error: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error fetching languages: {e}")
            raise Judge0ServiceError(f"Failed to fetch languages: {e}")

    async def get_statuses(self) -> List[Judge0Status]:
        """
        Fetch execution statuses from Judge0.

        Returns:
            List of execution statuses

        Raises:
            ConnectionError: If connection to Judge0 fails
            ServiceUnavailableError: If Judge0 service is unavailable
        """
        try:
            client = await self.get_client()
            response = await client.get("/statuses")
            response.raise_for_status()
            data = response.json()
            return [Judge0Status(**status) for status in data]
        except httpx.ConnectError as e:
            logger.error(f"Failed to connect to Judge0: {e}")
            raise ConnectionError(f"Failed to connect to Judge0: {e}")
        except httpx.HTTPStatusError as e:
            logger.error(f"Judge0 returned error status: {e.response.status_code}")
            if e.response.status_code >= 500:
                raise ServiceUnavailableError("Judge0 service unavailable")
            raise Judge0ServiceError(f"Judge0 error: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error fetching statuses: {e}")
            raise Judge0ServiceError(f"Failed to fetch statuses: {e}")

    async def submit_code(
        self,
        language_id: int,
        source_code: str,
        stdin: str = ""
    ) -> str:
        """
        Submit code to Judge0 for execution.

        Args:
            language_id: Programming language ID
            source_code: Source code (plain text, will be Base64 encoded)
            stdin: Standard input (plain text, will be Base64 encoded)

        Returns:
            Submission token

        Raises:
            ConnectionError: If connection to Judge0 fails
            QueueLimitError: If Judge0 queue limit is reached
            ServiceUnavailableError: If Judge0 service is unavailable
            InvalidLanguageError: If language ID is invalid
        """
        try:
            client = await self.get_client()
            request = Judge0SubmissionRequest(
                language_id=language_id,
                source_code=encode_to_base64(source_code),
                stdin=encode_to_base64(stdin),
                wait=False
            )
            response = await client.post(
                "/submissions",
                params={"base64_encoded": "true", "wait": "false"},
                json=request.model_dump(exclude_none=True)
            )
            response.raise_for_status()
            data = response.json()
            return data.get("token")
        except httpx.HTTPStatusError as e:
            logger.error(f"Judge0 returned error status: {e.response.status_code}")
            if e.response.status_code == 429:
                raise QueueLimitError("Judge0 queue limit reached")
            elif e.response.status_code >= 500:
                raise ServiceUnavailableError("Judge0 service unavailable")
            elif e.response.status_code in (400, 404, 422):
                raise InvalidLanguageError("Invalid language ID")
            raise Judge0ServiceError(f"Judge0 error: {e.response.status_code}")
        except httpx.ConnectError as e:
            logger.error(f"Failed to connect to Judge0: {e}")
            raise ConnectionError(f"Failed to connect to Judge0: {e}")
        except Exception as e:
            logger.error(f"Unexpected error submitting code: {e}")
            raise Judge0ServiceError(f"Failed to submit code: {e}")

    async def get_submission(self, token: str) -> Judge0SubmissionResponse:
        """
        Get submission status and result from Judge0.

        Args:
            token: Submission token

        Returns:
            Submission response with decoded output fields

        Raises:
            ConnectionError: If connection to Judge0 fails
            ServiceUnavailableError: If Judge0 service is unavailable
        """
        try:
            client = await self.get_client()
            response = await client.get(
                f"/submissions/{token}",
                params={"base64_encoded": "true"}
            )
            response.raise_for_status()
            data = response.json()
            return Judge0SubmissionResponse(**data)
        except httpx.ConnectError as e:
            logger.error(f"Failed to connect to Judge0: {e}")
            raise ConnectionError(f"Failed to connect to Judge0: {e}")
        except httpx.HTTPStatusError as e:
            logger.error(f"Judge0 returned error status: {e.response.status_code}")
            if e.response.status_code >= 500:
                raise ServiceUnavailableError("Judge0 service unavailable")
            raise Judge0ServiceError(f"Judge0 error: {e.response.status_code}")
        except Exception as e:
            logger.error(f"Unexpected error fetching submission: {e}")
            raise Judge0ServiceError(f"Failed to fetch submission: {e}")

    async def poll_submission(
        self,
        token: str,
        timeout: Optional[float] = None
    ) -> Judge0SubmissionResponse:
        """
        Poll submission status until completion or timeout.

        Args:
            token: Submission token
            timeout: Maximum time to wait in seconds (uses config default if None)

        Returns:
            Final submission response

        Raises:
            ConnectionError: If connection to Judge0 fails
            ServiceUnavailableError: If Judge0 service is unavailable
            asyncio.TimeoutError: If polling timeout is exceeded
        """
        if timeout is None:
            timeout = settings.polling_timeout

        interval = settings.polling_interval
        start_time = asyncio.get_event_loop().time()

        while True:
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed >= timeout:
                raise asyncio.TimeoutError(f"Submission polling timeout after {timeout}s")

            submission = await self.get_submission(token)

            if submission.status_id in TERMINAL_STATUSES:
                return submission

            await asyncio.sleep(interval)

    async def execute_code(
        self,
        language_id: int,
        source_code: str,
        stdin: str = ""
    ) -> dict:
        """
        Execute code synchronously (submit + poll).

        Args:
            language_id: Programming language ID
            source_code: Source code (plain text)
            stdin: Standard input (plain text)

        Returns:
            Dictionary with execution results including decoded output

        Raises:
            ConnectionError: If connection to Judge0 fails
            QueueLimitError: If Judge0 queue limit is reached
            ServiceUnavailableError: If Judge0 service is unavailable
            InvalidLanguageError: If language ID is invalid
            CompilationError: If code compilation fails
            RuntimeError: If code execution fails at runtime
            TimeLimitError: If code execution exceeds time limit
            asyncio.TimeoutError: If polling timeout is exceeded
        """
        token = await self.submit_code(language_id, source_code, stdin)
        submission = await self.poll_submission(token)

        # Decode Base64 fields
        stdout = safe_decode_from_base64(submission.stdout)
        stderr = safe_decode_from_base64(submission.stderr)
        compile_output = safe_decode_from_base64(submission.compile_output)
        message = safe_decode_from_base64(submission.message)

        # Map status ID to description
        status_descriptions = {
            1: "Queued",
            2: "Processing",
            3: "Accepted",
            4: "Wrong Answer",
            5: "Time Limit Exceeded",
            6: "Compilation Error",
            7: "Runtime Error",
            8: "Internal Error",
            11: "Executable Compilation Error",
            12: "Out of Memory",
        }
        status = status_descriptions.get(submission.status_id, "Unknown")

        # Raise appropriate exceptions for error statuses
        if submission.status_id == 6:
            detail = compile_output or message or "Compilation failed"
            # Preserve compile-time sandbox TLE as a result (not a generic CompilationError)
            # so the UI can distinguish engine limits from user syntax errors.
            if is_compilation_time_limit_message(detail, message, stderr):
                return {
                    "token": token,
                    "status_id": 6,
                    "status": "Compilation Time Limit Exceeded",
                    "output": stdout or "",
                    "error": stderr if stderr else None,
                    "compile_output": detail,
                    "execution_time": submission.time,
                    "memory_kb": int(submission.memory) if submission.memory is not None else None,
                }
            raise CompilationError(detail)
        elif submission.status_id == 7:
            raise RuntimeError(stderr or "Runtime error")
        elif submission.status_id == 5:
            raise TimeLimitError("Execution time limit exceeded")
        elif submission.status_id == 12:
            raise RuntimeError("Out of memory")

        # Build result dictionary
        result = {
            "token": token,
            "status_id": submission.status_id,
            "status": status,
            "output": stdout,
            "error": stderr if stderr else None,
            "compile_output": compile_output if compile_output else None,
            "execution_time": submission.time,
            # Judge0 reports memory in kilobytes — preserve that unit.
            "memory_kb": int(submission.memory) if submission.memory is not None else None,
        }

        return result

    async def check_health(self) -> bool:
        """
        Lightweight Judge0 reachability probe (does not fetch full languages).

        Only 2xx counts as healthy — 401/403/404 must not mark Standard available.
        """
        try:
            client = await self.get_client()
            # Prefer /about; fall back to /languages if older Judge0 builds omit it.
            for path in ("/about", "/languages"):
                try:
                    response = await client.get(path, timeout=5.0)
                    if 200 <= response.status_code < 300:
                        return True
                except Exception:
                    continue
            return False
        except Exception:
            return False
