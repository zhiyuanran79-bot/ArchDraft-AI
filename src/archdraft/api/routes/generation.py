"""Drawing generation endpoints."""

import json
import os
import tempfile
import uuid

from fastapi import APIRouter, HTTPException

from archdraft.api.models import GenerateRequest, GenerateResponse, SheetResult
from archdraft.core.logging import get_logger
from archdraft.core.registry import SheetRegistry
from archdraft.schemas import BuildingModel

logger = get_logger(__name__)
router = APIRouter(prefix="/generate", tags=["generation"])


def _run_generation(model_json: str, output_dir: str, job_id: str, full_set: bool) -> GenerateResponse:
    """Shared generation logic for all endpoints."""
    try:
        data = json.loads(model_json)
        model = BuildingModel.model_validate(data)
    except (json.JSONDecodeError, Exception) as e:
        raise HTTPException(status_code=400, detail=f"Invalid model JSON: {e}")

    os.makedirs(output_dir, exist_ok=True)
    logger.info("Generating documents for job %s in %s", job_id, output_dir)

    registry = SheetRegistry.with_defaults()
    if not full_set:
        registry = registry.architectural()

    results = registry.generate_all(model, output_dir, job_id)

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
        output_dir=output_dir,
        sheets=sheets,
        total_sheets=len(sheets),
    )


@router.post("", response_model=GenerateResponse)
async def generate(req: GenerateRequest) -> GenerateResponse:
    """Generate construction documents from a BuildingModel JSON."""
    job_id = req.job_id or uuid.uuid4().hex[:12]
    output_dir = tempfile.mkdtemp(prefix=f"archdraft_{job_id}_")
    return _run_generation(req.model_json, output_dir, job_id, req.full_set)


@router.post("/full", response_model=GenerateResponse)
async def generate_full(req: GenerateRequest) -> GenerateResponse:
    """Generate full drawing set (architectural + structural + MEP)."""
    req.full_set = True
    return await generate(req)
