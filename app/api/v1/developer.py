"""External developer compiler API (X-API-Key authenticated)."""

from typing import List

from fastapi import APIRouter, HTTPException, status

from app.core.deps import ApiKeyContext, DbSession
from app.logger import logger
from app.schemas.developer import (
    DeveloperExecuteRequest,
    DeveloperExecuteResponse,
    DeveloperSubmissionCreatedResponse,
    DeveloperSubmissionResultResponse,
    QuotaResponse,
    UsageResponse,
)
from app.schemas.judge0 import Judge0Language
from app.services.developer_service import (
    developer_execute,
    developer_get_submission,
    developer_submit,
)
from app.services.judge0_service import (
    ConnectionError,
    InvalidLanguageError,
    Judge0ServiceError,
    QueueLimitError,
    ServiceUnavailableError,
)
from app.services.usage_service import get_usage_snapshot

router = APIRouter(prefix="/developer", tags=["developer"])


async def _maybe_await(value):
    """Support images where catalog helpers are sync or async."""
    if hasattr(value, "__await__"):
        return await value
    return value


@router.get("/languages", response_model=List[Judge0Language])
async def developer_languages(_: ApiKeyContext):
    """Same degraded catalog as studio /languages (no hard 503 when Judge0 is down)."""
    try:
        from app.services.execution_dispatch import list_languages_for_studio
    except ImportError:
        list_languages_for_studio = None  # type: ignore[assignment]

    if list_languages_for_studio is not None:
        return await _maybe_await(list_languages_for_studio())

    # Older images without the studio catalog helper.
    from app.services.judge0_service import Judge0Service

    judge0 = Judge0Service()
    try:
        return await judge0.get_languages()
    finally:
        await judge0.close()


@router.get("/runtimes")
async def developer_runtimes(db: DbSession, _: ApiKeyContext):
    """Execution runtime profiles (standard Judge0 + enhanced Python) for external clients."""
    from app.services.execution_dispatch import list_runtime_profiles

    return await _maybe_await(list_runtime_profiles(db))


@router.post("/execute", response_model=DeveloperExecuteResponse)
async def developer_execute_endpoint(
    payload: DeveloperExecuteRequest,
    db: DbSession,
    context: ApiKeyContext,
):
    client, api_key = context
    try:
        result = await developer_execute(
            db,
            client=client,
            api_key=api_key,
            language_id=payload.language_id,
            source_code=payload.source_code,
            stdin=payload.stdin,
            runtime_id=payload.runtime_id,
            project_id=payload.project_id,
        )
        return result
    except HTTPException:
        raise
    except InvalidLanguageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except QueueLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))
    except (ConnectionError, ServiceUnavailableError) as exc:
        logger.error("Developer execute Judge0 failure: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Judge0 service unavailable",
        )
    except Judge0ServiceError as exc:
        # Map unexpected Judge0 client errors (e.g. 422) to 400 instead of 500.
        logger.warning("Developer execute Judge0 client error: %s", exc)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception as exc:
        logger.error("Unexpected developer execute error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to execute code",
        )


@router.post(
    "/submissions",
    response_model=DeveloperSubmissionCreatedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def developer_submit_endpoint(
    payload: DeveloperExecuteRequest,
    db: DbSession,
    context: ApiKeyContext,
):
    client, api_key = context
    try:
        return await developer_submit(
            db,
            client=client,
            api_key=api_key,
            language_id=payload.language_id,
            source_code=payload.source_code,
            stdin=payload.stdin,
        )
    except HTTPException:
        raise
    except InvalidLanguageError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except QueueLimitError as exc:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc))
    except (ConnectionError, ServiceUnavailableError):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Judge0 service unavailable",
        )


@router.get("/submissions/{submission_id}", response_model=DeveloperSubmissionResultResponse)
async def developer_get_submission_endpoint(
    submission_id: str,
    db: DbSession,
    context: ApiKeyContext,
):
    client, _ = context
    result = await developer_get_submission(
        db,
        client=client,
        submission_id=submission_id,
    )
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found")
    return result


@router.get("/usage", response_model=UsageResponse)
def developer_usage(db: DbSession, context: ApiKeyContext):
    client, _ = context
    return get_usage_snapshot(db, client)


@router.get("/quota", response_model=QuotaResponse)
def developer_quota(db: DbSession, context: ApiKeyContext):
    client, _ = context
    return get_usage_snapshot(db, client)
