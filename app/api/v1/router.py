"""
API v1 router for the compiler backend.
"""
from typing import List

from fastapi import APIRouter, HTTPException, status

from app.core.deps import CurrentUser, DbSession
from app.logger import logger
from app.schemas.execute import (
    ExecuteRequest,
    ExecuteResponse,
    SubmissionResponse,
    SubmissionResultResponse,
)
from app.schemas.health import HealthResponse
from app.schemas.judge0 import Judge0Language, Judge0Status
from app.services.judge0_service import (
    Judge0Service,
    CompilationError,
    ConnectionError,
    InvalidLanguageError,
    QueueLimitError,
    RuntimeError,
    ServiceUnavailableError,
    TimeLimitError,
)
from app.services.execution_dispatch import dispatch_execute, list_runtime_profiles
from app.services.studio_service import begin_studio_execution, finish_studio_execution

router = APIRouter(prefix="/api/v1", tags=["v1"])

# Platform routers (auth, clients, API keys, developer CaaS API)
from app.api.v1.auth import router as auth_router  # noqa: E402
from app.api.v1.clients import router as clients_router  # noqa: E402
from app.api.v1.api_keys import router as api_keys_router  # noqa: E402
from app.api.v1.developer import router as developer_router  # noqa: E402
from app.api.v1.dashboard import router as dashboard_router  # noqa: E402
from app.api.v1.admin import router as admin_router  # noqa: E402
from app.api.v1.packages import router as packages_router  # noqa: E402
from app.api.v1.packages import admin_router as admin_packages_router  # noqa: E402
from app.api.v1.lsp import router as lsp_router  # noqa: E402
from app.api.v1.intellisense import router as intellisense_router  # noqa: E402

router.include_router(auth_router)
router.include_router(clients_router)
router.include_router(api_keys_router)
router.include_router(developer_router)
router.include_router(dashboard_router)
router.include_router(admin_router)
router.include_router(packages_router)
router.include_router(admin_packages_router)
router.include_router(lsp_router)
router.include_router(intellisense_router)


@router.get("/health/live")
async def health_live():
    """
    Liveness probe — process is up. Does not check downstream dependencies.
    """
    return {"status": "live", "service": "backend"}


@router.get("/health/ready")
async def health_ready(db: DbSession):
    """
    Readiness probe — can accept intended workload (DB reachable).
    Judge0 / Redis / language-server are reported but do not all block readiness
    for non-execution API traffic; degraded dependencies are surfaced explicitly.
    """
    from sqlalchemy import text

    database = "unhealthy"
    try:
        db.execute(text("SELECT 1"))
        database = "healthy"
    except Exception as e:  # noqa: BLE001
        logger.warning("Readiness DB check failed: %s", e)

    judge0_status = "unhealthy"
    languages_count = 0
    judge0_service = Judge0Service()
    try:
        languages = await judge0_service.get_languages()
        judge0_status = "healthy"
        languages_count = len(languages)
    except Exception as e:  # noqa: BLE001
        logger.warning("Readiness Judge0 check failed: %s", e)
    finally:
        await judge0_service.close()

    ready = database == "healthy"
    payload = {
        "status": "ready" if ready else "not_ready",
        "database": database,
        "judge0": judge0_status,
        "languages_count": languages_count,
    }
    if not ready:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=payload)
    return payload


@router.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Check backend and Judge0 availability.

    Returns:
        Health status including backend status, Judge0 status, and language count
    """
    judge0_service = Judge0Service()
    judge0_status = "unhealthy"
    languages_count = 0

    try:
        languages = await judge0_service.get_languages()
        judge0_status = "healthy"
        languages_count = len(languages)
    except Exception as e:
        logger.warning(f"Judge0 health check failed: {e}")
        judge0_status = "unhealthy"
    finally:
        await judge0_service.close()

    return HealthResponse(
        backend_status="healthy",
        judge0_status=judge0_status,
        languages_count=languages_count
    )


@router.get("/languages", response_model=List[Judge0Language])
async def get_languages():
    """
    Retrieve supported programming languages.

    Returns:
        List of supported programming languages with IDs
    """
    judge0_service = Judge0Service()
    try:
        languages = await judge0_service.get_languages()
        return languages
    except ConnectionError as e:
        logger.error(f"Connection error fetching languages: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to connect to Judge0 service"
        )
    except ServiceUnavailableError as e:
        logger.error(f"Judge0 service unavailable: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Judge0 service unavailable"
        )
    except Exception as e:
        logger.error(f"Unexpected error fetching languages: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch languages"
        )
    finally:
        await judge0_service.close()


@router.get("/statuses", response_model=List[Judge0Status])
async def get_statuses():
    """
    Retrieve supported execution statuses.

    Returns:
        List of execution statuses with IDs
    """
    judge0_service = Judge0Service()
    try:
        statuses = await judge0_service.get_statuses()
        return statuses
    except ConnectionError as e:
        logger.error(f"Connection error fetching statuses: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to connect to Judge0 service"
        )
    except ServiceUnavailableError as e:
        logger.error(f"Judge0 service unavailable: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Judge0 service unavailable"
        )
    except Exception as e:
        logger.error(f"Unexpected error fetching statuses: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch statuses"
        )
    finally:
        await judge0_service.close()


@router.get("/runtimes")
def list_runtimes(db: DbSession, _: CurrentUser):
    """List Python execution profiles (Standard Judge0 vs Enhanced isolated)."""
    return list_runtime_profiles(db)


@router.post("/execute", response_model=ExecuteResponse, status_code=status.HTTP_200_OK)
async def execute_code(
    request: ExecuteRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    Authenticated IDE execution endpoint.

    Requires JWT authentication and enforces the caller's studio-client quotas
    so public anonymous calls cannot bypass CaaS limits.

    Optional ``runtime_id``:
    - ``python-standard`` (default): Judge0
    - ``python-enhanced``: isolated approved-package executor
    """
    studio_client = begin_studio_execution(db, current_user)
    try:
        result = await dispatch_execute(
            db,
            language_id=request.language_id,
            source_code=request.source_code,
            stdin=request.stdin,
            runtime_id=request.runtime_id,
            project_id=request.project_id,
            user=current_user,
        )
        finish_studio_execution(
            db,
            client=studio_client,
            language_id=request.language_id,
            status_id=result.get("status_id"),
            status_label=result.get("status"),
            execution_time=result.get("execution_time"),
            memory_kb=result.get("memory_kb"),
            success=result.get("status_id") == 3,
            submission_id=None,
        )
        return ExecuteResponse(**result)
    except HTTPException:
        raise
    except InvalidLanguageError as e:
        logger.warning(f"Invalid language ID: {request.language_id}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except CompilationError as e:
        logger.info(f"Compilation error for language {request.language_id}")
        finish_studio_execution(
            db,
            client=studio_client,
            language_id=request.language_id,
            status_id=6,
            status_label="Compilation Error",
            execution_time=None,
            memory_kb=None,
            success=False,
        )
        return ExecuteResponse(
            token="",
            status_id=6,
            status="Compilation Error",
            output="",
            error=None,
            compile_output=str(e),
            execution_time=None,
            memory_kb=None
        )
    except RuntimeError as e:
        logger.info(f"Runtime error for language {request.language_id}")
        finish_studio_execution(
            db,
            client=studio_client,
            language_id=request.language_id,
            status_id=7,
            status_label="Runtime Error",
            execution_time=None,
            memory_kb=None,
            success=False,
        )
        return ExecuteResponse(
            token="",
            status_id=7,
            status="Runtime Error",
            output="",
            error=str(e),
            compile_output=None,
            execution_time=None,
            memory_kb=None
        )
    except TimeLimitError as e:
        logger.info(f"Time limit exceeded for language {request.language_id}")
        finish_studio_execution(
            db,
            client=studio_client,
            language_id=request.language_id,
            status_id=5,
            status_label="Time Limit Exceeded",
            execution_time=None,
            memory_kb=None,
            success=False,
        )
        return ExecuteResponse(
            token="",
            status_id=5,
            status="Time Limit Exceeded",
            output="",
            error=str(e),
            compile_output=None,
            execution_time=None,
            memory_kb=None
        )
    except ConnectionError as e:
        logger.error(f"Connection error executing code: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to connect to execution service"
        )
    except QueueLimitError as e:
        logger.warning(f"Queue limit exceeded: {e}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e)
        )
    except ServiceUnavailableError as e:
        logger.error(f"Execution service unavailable: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Execution service unavailable"
        )
    except TimeoutError as e:
        logger.error(f"Execution polling timeout: {e}")
        raise HTTPException(
            status_code=status.HTTP_408_REQUEST_TIMEOUT,
            detail="Code execution timed out"
        )
    except Exception as e:
        logger.error(f"Unexpected error executing code: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to execute code"
        )


@router.post("/submissions", response_model=SubmissionResponse, status_code=status.HTTP_202_ACCEPTED)
async def submit_code(
    request: ExecuteRequest,
    db: DbSession,
    current_user: CurrentUser,
):
    """
    Authenticated asynchronous IDE submission endpoint.
    Requires JWT and enforces studio-client quotas.
    """
    studio_client = begin_studio_execution(db, current_user)
    judge0_service = Judge0Service()
    try:
        token = await judge0_service.submit_code(
            language_id=request.language_id,
            source_code=request.source_code,
            stdin=request.stdin
        )
        finish_studio_execution(
            db,
            client=studio_client,
            language_id=request.language_id,
            status_id=1,
            status_label="Queued",
            execution_time=None,
            memory_kb=None,
            success=False,
        )
        return SubmissionResponse(token=token)
    except InvalidLanguageError as e:
        logger.warning(f"Invalid language ID: {request.language_id}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except ConnectionError as e:
        logger.error(f"Connection error submitting code: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to connect to Judge0 service"
        )
    except QueueLimitError as e:
        logger.warning(f"Queue limit exceeded: {e}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e)
        )
    except ServiceUnavailableError as e:
        logger.error(f"Judge0 service unavailable: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Judge0 service unavailable"
        )
    except Exception as e:
        logger.error(f"Unexpected error submitting code: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit code"
        )
    finally:
        await judge0_service.close()


@router.get("/submissions/{token}", response_model=SubmissionResultResponse)
async def get_submission(token: str):
    """
    Retrieve submission status and execution result.

    Use this endpoint to poll for the result of an asynchronously submitted code.
    The submission may still be in progress (status: Queued or Processing).

    Args:
        token: Submission token returned by POST /api/v1/submissions

    Returns:
        Submission result including status, output, errors, execution time, and memory

    Raises:
        404: Submission not found
        503: Judge0 service unavailable
    """
    judge0_service = Judge0Service()
    try:
        submission = await judge0_service.get_submission(token)

        # Decode Base64 fields
        from app.utils.base64 import safe_decode_from_base64
        stdout = safe_decode_from_base64(submission.stdout)
        stderr = safe_decode_from_base64(submission.stderr)
        compile_output = safe_decode_from_base64(submission.compile_output)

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
        execution_status = status_descriptions.get(submission.status_id, "Unknown")

        return SubmissionResultResponse(
            token=token,
            status_id=submission.status_id,
            status=execution_status,
            output=stdout,
            error=stderr if stderr else None,
            compile_output=compile_output if compile_output else None,
            execution_time=submission.time,
            memory_kb=submission.memory // 1024 if submission.memory else None,
        )
    except ConnectionError as e:
        logger.error(f"Connection error fetching submission: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Failed to connect to Judge0 service"
        )
    except ServiceUnavailableError as e:
        logger.error(f"Judge0 service unavailable: {e}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Judge0 service unavailable"
        )
    except Exception as e:
        logger.error(f"Unexpected error fetching submission: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to fetch submission"
        )
    finally:
        await judge0_service.close()
