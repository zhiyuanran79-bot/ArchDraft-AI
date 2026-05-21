import os
import uuid
from fastapi import APIRouter, HTTPException
from app.schemas.canonical import BuildingModel
from app.cad.writer import generate_dxf

router = APIRouter(prefix="/jobs", tags=["jobs"])

OUTPUT_BASE = os.path.join(os.path.dirname(__file__), "..", "..", "output")


@router.post("", status_code=201)
async def create_job(building: BuildingModel):
    job_id = str(uuid.uuid4())[:8]
    output_dir = os.path.join(OUTPUT_BASE, job_id)

    try:
        result = generate_dxf(building, output_dir, job_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DXF generation failed: {str(e)}")

    return {
        "job_id": job_id,
        "dxf_path": os.path.abspath(result["dxf_path"]),
        "json_path": os.path.abspath(result["json_path"]),
        "rules_path": os.path.abspath(result["rules_path"]),
        "checklist_path": os.path.abspath(result["checklist_path"]),
        "disclaimer_path": os.path.abspath(result["disclaimer_path"]),
        "assumptions": result["assumptions"],
    }
