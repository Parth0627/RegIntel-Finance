import logging
from typing import Any

from celery.result import AsyncResult
from fastapi import APIRouter, Depends

from app.core.envelope import create_envelope
from app.schemas.parsing import JobStatusResponse
from app.workers.celery_app import celery_app
from app.api.deps_auth import require_admin

logger = logging.getLogger("regintel.api.jobs")
router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get(
    "/{job_id}",
    summary="Get background job status and progress",
    description="Check the execution status and progress metrics of an asynchronous Celery task.", dependencies=[Depends(require_admin)],
)
async def get_job_status(job_id: str) -> Any:
    """Fetch status and progress for a Celery task."""
    async_result = AsyncResult(job_id, app=celery_app)

    status = async_result.status
    result: dict[str, Any] | None = None
    error: str | None = None
    progress: dict[str, Any] | None = None

    if status == "SUCCESS":
        res_data = async_result.result
        if isinstance(res_data, dict):
            result = res_data
        else:
            result = {"output": str(res_data)}
    elif status == "FAILURE":
        error = str(async_result.result)
    elif status == "PROGRESS" and isinstance(async_result.info, dict):
        progress = async_result.info

    job_data = JobStatusResponse(
        job_id=job_id,
        status=status,
        progress=progress,
        result=result,
        error=error,
    )

    return create_envelope(
        status="ok" if status != "FAILURE" else "error",
        data=job_data.model_dump(),
    )
