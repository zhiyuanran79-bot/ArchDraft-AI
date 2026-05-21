import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.routers import jobs

app = FastAPI(
    title="ArchDraft-AI",
    description="AI-assisted architectural CAD draft generation",
    version="0.1.0",
)

app.include_router(jobs.router)

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)
app.mount("/output", StaticFiles(directory=OUTPUT_DIR), name="output")


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}


@app.get("/")
async def index():
    templates_dir = os.path.join(os.path.dirname(__file__), "templates")
    return FileResponse(os.path.join(templates_dir, "index.html"))
