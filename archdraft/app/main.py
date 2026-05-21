from fastapi import FastAPI
from app.routers import jobs

app = FastAPI(
    title="ArchDraft-AI",
    description="AI-assisted architectural CAD draft generation",
    version="0.1.0",
)

app.include_router(jobs.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
