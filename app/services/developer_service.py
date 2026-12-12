"""Developer-facing compiler API orchestration."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.base import utcnow
from app.db.models import ApiKey, Client, CodeSubmission
from app.logger import logger
from app.services.api_key_service import touch_api_key_last_used
from app.services.judge0_service import (
    CompilationError,
    Judge0Service,
    RuntimeError as Judge0RuntimeError,
    TimeLimitError,
)
from app.services.usage_service import (
    record_execution_log,
    reserve_quota,
)


STATUS_MAP = {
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


def _memory_kb_from_judge0(memory_value: int | None) -> int | None:
    """
    Judge0 reports memory in kilobytes.
    Preserve that unit directly in memory_kb.
    """
    if memory_value is None:
        return None
    return int(memory_value)


async def developer_execute(
    db: Session,
    *,
    client: Client,
    api_key: ApiKey,
    language_id: int,
    source_code: str,
    stdin: str = "",
    runtime_id: str | None = None,
    project_id: int | None = None,
) -> dict:
    from app.db.models import User
    from app.services.execution_dispatch import dispatch_execute

    reserve_quota(db, client)
    touch_api_key_last_used(db, api_key)

    submission = CodeSubmission(
        client_id=client.id,
        api_key_id=api_key.id,
        language_id=language_id,
        status="Queued",
        status_id=1,
        source_code=source_code if settings.retain_source_code else None,
        stdin=stdin if settings.retain_source_code else None,
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    owner = db.get(User, client.owner_user_id) if project_id else None
    try:
        result = await dispatch_execute(
            db,
            language_id=language_id,
            source_code=source_code,
            stdin=stdin,
            runtime_id=runtime_id,
            project_id=project_id,
            user=owner,
        )
        submission.judge0_token = result.get("token")
        submission.status_id = result.get("status_id")
        submission.status = result.get("status")
        submission.output = result.get("output")
        submission.error = result.get("error")
        submission.compile_output = result.get("compile_output")
        submission.execution_time = result.get("execution_time")
        submission.memory_kb = result.get("memory_kb")
        submission.finished_at = utcnow()
        db.add(submission)
        db.commit()

        record_execution_log(
            db,
            client_id=client.id,
            api_key_id=api_key.id,
            submission_id=submission.id,
            language_id=language_id,
            status_id=submission.status_id,
            status_label=submission.status,
            execution_time=submission.execution_time,
            memory_kb=submission.memory_kb,
            success=submission.status_id == 3,
        )
        return {
            "id": submission.id,
            "token": submission.judge0_token,
            "status_id": submission.status_id,
            "status": submission.status,
            "output": submission.output,
            "error": submission.error,
            "compile_output": submission.compile_output,
            "execution_time": submission.execution_time,
            "memory_kb": submission.memory_kb,
            "runtime_id": result.get("runtime_id"),
        }
    except CompilationError as exc:
        return _finalize_error(
            db,
            submission=submission,
            client=client,
            api_key=api_key,
            language_id=language_id,
            status_id=6,
            status="Compilation Error",
            compile_output=str(exc),
        )
    except Judge0RuntimeError as exc:
        return _finalize_error(
            db,
            submission=submission,
            client=client,
            api_key=api_key,
            language_id=language_id,
            status_id=7,
            status="Runtime Error",
            error=str(exc),
        )
    except TimeLimitError as exc:
        return _finalize_error(
            db,
            submission=submission,
            client=client,
            api_key=api_key,
            language_id=language_id,
            status_id=5,
            status="Time Limit Exceeded",
            error=str(exc),
        )


def _finalize_error(
    db: Session,
    *,
    submission: CodeSubmission,
    client: Client,
    api_key: ApiKey,
    language_id: int,
    status_id: int,
    status: str,
    error: str | None = None,
    compile_output: str | None = None,
) -> dict:
    submission.status_id = status_id
    submission.status = status
    submission.error = error
    submission.compile_output = compile_output
    submission.finished_at = utcnow()
    db.add(submission)
    db.commit()

    record_execution_log(
        db,
        client_id=client.id,
        api_key_id=api_key.id,
        submission_id=submission.id,
        language_id=language_id,
        status_id=status_id,
        status_label=status,
        execution_time=None,
        memory_kb=None,
        success=False,
    )
    return {
        "id": submission.id,
        "token": submission.judge0_token,
        "status_id": status_id,
        "status": status,
        "output": "",
        "error": error,
        "compile_output": compile_output,
        "execution_time": None,
        "memory_kb": None,
    }


async def developer_submit(
    db: Session,
    *,
    client: Client,
    api_key: ApiKey,
    language_id: int,
    source_code: str,
    stdin: str = "",
) -> dict:
    reserve_quota(db, client)
    touch_api_key_last_used(db, api_key)

    submission = CodeSubmission(
        client_id=client.id,
        api_key_id=api_key.id,
        language_id=language_id,
        status="Queued",
        status_id=1,
        source_code=source_code if settings.retain_source_code else None,
        stdin=stdin if settings.retain_source_code else None,
    )
    db.add(submission)
    db.commit()
    db.refresh(submission)

    judge0 = Judge0Service()
    try:
        token = await judge0.submit_code(language_id, source_code, stdin)
        submission.judge0_token = token
        db.add(submission)
        db.commit()
        record_execution_log(
            db,
            client_id=client.id,
            api_key_id=api_key.id,
            submission_id=submission.id,
            language_id=language_id,
            status_id=1,
            status_label="Queued",
            execution_time=None,
            memory_kb=None,
            success=False,
        )
        return {"id": submission.id, "token": token}
    finally:
        await judge0.close()


async def developer_get_submission(
    db: Session,
    *,
    client: Client,
    submission_id: str,
) -> dict:
    submission = db.scalar(
        select(CodeSubmission).where(
            CodeSubmission.id == submission_id,
            CodeSubmission.client_id == client.id,
        )
    )
    if submission is None:
        return None

    # Refresh non-terminal submissions from Judge0 when a token exists.
    if (
        submission.judge0_token
        and submission.status_id not in {3, 4, 5, 6, 7, 8, 11, 12}
    ):
        judge0 = Judge0Service()
        try:
            remote = await judge0.get_submission(submission.judge0_token)
            from app.utils.base64 import safe_decode_from_base64

            submission.status_id = remote.status_id
            submission.status = STATUS_MAP.get(remote.status_id, "Unknown")
            submission.output = safe_decode_from_base64(remote.stdout)
            submission.error = safe_decode_from_base64(remote.stderr) or None
            submission.compile_output = (
                safe_decode_from_base64(remote.compile_output) or None
            )
            submission.execution_time = remote.time
            submission.memory_kb = _memory_kb_from_judge0(remote.memory)
            if remote.status_id in {3, 4, 5, 6, 7, 8, 11, 12}:
                submission.finished_at = utcnow()
            db.add(submission)
            db.commit()
        except Exception as exc:
            logger.warning("Failed refreshing submission %s: %s", submission_id, exc)
        finally:
            await judge0.close()

    return {
        "id": submission.id,
        "token": submission.judge0_token,
        "status_id": submission.status_id,
        "status": submission.status,
        "output": submission.output or "",
        "error": submission.error,
        "compile_output": submission.compile_output,
        "execution_time": submission.execution_time,
        "memory_kb": submission.memory_kb,
        "language_id": submission.language_id,
        "created_at": submission.created_at,
        "finished_at": submission.finished_at,
    }
