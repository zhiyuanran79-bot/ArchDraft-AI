"""Drawing generation endpoints."""

import json
import os
import re
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from pydantic import ValidationError as PydanticValidationError

from archdraft.api.models import GenerateRequest, GenerateResponse, SheetResult
from archdraft.config import ArchDraftSettings, get_settings
from archdraft.core.errors import GenerationError
from archdraft.core.logging import get_logger
from archdraft.core.registry import SheetRegistry
from archdraft.schemas import BuildingModel

logger = get_logger(__name__)
router = APIRouter(prefix="/generate", tags=["generation"])
_JOB_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def _settings_from_request(request: Request) -> ArchDraftSettings:
    return getattr(request.app.state, "settings", get_settings())


def _resolve_job_id(job_id: str) -> str:
    value = job_id.strip() if job_id else uuid.uuid4().hex[:12]
    if not _JOB_ID_RE.fullmatch(value):
        raise HTTPException(
            status_code=400,
            detail="Invalid job_id. Use 1-64 characters: letters, digits, underscore, dash, or dot.",
        )
    return value


def _run_generation(
    model_json: str,
    output_dir: Path,
    job_id: str,
    full_set: bool,
    strict: bool,
) -> GenerateResponse:
    """Shared generation logic for all endpoints."""
    try:
        data = json.loads(model_json)
        model = BuildingModel.model_validate(data)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=400, detail=f"Invalid JSON: {e}") from e
    except PydanticValidationError as e:
        raise HTTPException(status_code=400, detail=f"Model validation error: {e}") from e

    output_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Generating documents for job %s in %s", job_id, output_dir)

    registry = SheetRegistry.with_defaults()
    if not full_set:
        registry = registry.architectural()

    try:
        results = registry.generate_all(model, str(output_dir), job_id, strict=strict)
    except GenerationError as e:
        logger.exception("Generation failed for job %s", job_id)
        raise HTTPException(
            status_code=500,
            detail={"error": "generation_failed", "sheet_id": e.sheet_id, "message": str(e)},
        ) from e
    except Exception as e:
        logger.exception("Unexpected generation failure for job %s", job_id)
        raise HTTPException(
            status_code=500,
            detail={"error": "generation_failed", "message": "Unexpected generation failure"},
        ) from e

    sheets = [
        SheetResult(
            sheet_id=sid,
            file_path=path,
            file_size_bytes=os.path.getsize(path) if path and os.path.exists(path) else 0,
        )
        for sid, path in sorted(results.items())
    ]

    return GenerateResponse(
        job_id=job_id,
        output_dir=str(output_dir),
        sheets=sheets,
        total_sheets=len(sheets),
    )


@router.post("", response_model=GenerateResponse)
async def generate(req: GenerateRequest, request: Request) -> GenerateResponse:
    """Generate construction documents from a BuildingModel JSON."""
    settings = _settings_from_request(request)
    job_id = _resolve_job_id(req.job_id)
    output_dir = settings.job_output_dir(job_id)
    return _run_generation(req.model_json, output_dir, job_id, req.full_set, settings.strict_generation)


@router.post("/full", response_model=GenerateResponse)
async def generate_full(req: GenerateRequest, request: Request) -> GenerateResponse:
    """Generate full drawing set (architectural + structural + MEP)."""
    full_req = req.model_copy(update={"full_set": True})
    return await generate(full_req, request)
