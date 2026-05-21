import os
import uuid
import tempfile
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from app.schemas.canonical import BuildingModel
from app.cad.writer import generate_dxf
from app.vlm.client import get_vlm_client

router = APIRouter(prefix="/jobs", tags=["jobs"])

OUTPUT_BASE = os.path.join(os.path.dirname(__file__), "..", "..", "output")

VLM_MODE = os.environ.get("VLM_MODE", "mock")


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
        "preview_path": os.path.abspath(result["preview_path"]),
        "json_path": os.path.abspath(result["json_path"]),
        "rules_path": os.path.abspath(result["rules_path"]),
        "checklist_path": os.path.abspath(result["checklist_path"]),
        "disclaimer_path": os.path.abspath(result["disclaimer_path"]),
        "assumptions": result["assumptions"],
    }


@router.post("/image", status_code=201)
async def create_job_from_image(
    image: UploadFile = File(...),
    building_type: str = Form(default="residential"),
    floors: int = Form(default=1),
    scale: str = Form(default="1:100"),
):
    suffix = os.path.splitext(image.filename or "image.png")[1] or ".png"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await image.read())
        tmp_path = tmp.name

    try:
        vlm = get_vlm_client(VLM_MODE)
        params = {"building_type": building_type, "floors": floors, "scale": scale}
        building = vlm.analyze(tmp_path, params=params)

        job_id = str(uuid.uuid4())[:8]
        output_dir = os.path.join(OUTPUT_BASE, job_id)
        result = generate_dxf(building, output_dir, job_id)

        return {
            "job_id": job_id,
            "vlm_mode": VLM_MODE,
            "dxf_path": os.path.abspath(result["dxf_path"]),
            "preview_path": os.path.abspath(result["preview_path"]),
            "json_path": os.path.abspath(result["json_path"]),
            "rules_path": os.path.abspath(result["rules_path"]),
            "checklist_path": os.path.abspath(result["checklist_path"]),
            "disclaimer_path": os.path.abspath(result["disclaimer_path"]),
            "assumptions": result["assumptions"],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image processing failed: {str(e)}")
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
