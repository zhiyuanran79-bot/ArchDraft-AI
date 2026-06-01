"""FastAPI application for ArchDraft-AI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from archdraft import __version__
from archdraft.api.routes import generation, health
from archdraft.config import ArchDraftSettings, get_settings


def create_app(settings: ArchDraftSettings | None = None) -> FastAPI:
    """Create a configured FastAPI application instance."""
    settings = settings or get_settings()
    api = FastAPI(
        title="ArchDraft-AI API",
        description="AI-powered construction document generator",
        version=__version__,
    )
    api.state.settings = settings

    if settings.cors_origins:
        api.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    api.include_router(health.router)
    api.include_router(generation.router)

    @api.get("/")
    async def root() -> dict:
        return {
            "service": "ArchDraft-AI",
            "version": __version__,
            "docs": "/docs",
        }

    return api


app = create_app()


def run() -> None:
    """Entry point for ``archdraft-api`` console script."""
    import uvicorn

    settings = get_settings()
    uvicorn.run("archdraft.api.app:app", host=settings.host, port=settings.port, reload=False)
