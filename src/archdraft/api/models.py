"""API request/response models."""

from pydantic import BaseModel, Field


class GenerateRequest(BaseModel):
    """Request body for POST /generate."""

    model_json: str = Field(..., description="JSON-encoded BuildingModel")
    job_id: str = Field(default="", description="Optional job identifier (default: auto-generated)")
    full_set: bool = Field(default=False, description="Generate full set including structural and MEP")
    png: bool = Field(default=False, description="Render PNG previews")
    svg: bool = Field(default=False, description="Render SVG previews")


class SheetResult(BaseModel):
    """Result for a single generated sheet."""

    sheet_id: str
    file_path: str
    file_size_bytes: int = 0


class GenerateResponse(BaseModel):
    """Response from POST /generate."""

    job_id: str
    output_dir: str
    sheets: list[SheetResult]
    total_sheets: int
    success: bool = True
    error: str | None = None


class HealthResponse(BaseModel):
    """Response from GET /health."""

    status: str = "ok"
    version: str = ""
    api_version: str = "v1"
