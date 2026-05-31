"""FastAPI application for ArchDraft-AI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from archdraft import __version__
from archdraft.api.routes import generation, health

app = FastAPI(
    title="ArchDraft-AI API",
    description="AI-powered construction document generator",
    version=__version__,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(generation.router)


@app.get("/")
async def root() -> dict:
    return {
        "service": "ArchDraft-AI",
        "version": __version__,
        "docs": "/docs",
    }


def run() -> None:
    """Entry point for ``archdraft-api`` console script."""
    import uvicorn

    uvicorn.run("archdraft.api.app:app", host="0.0.0.0", port=8000, reload=False)
