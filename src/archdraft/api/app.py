"""FastAPI application for ArchDraft-AI."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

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


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the ArchDraft-AI API server")
    parser.add_argument("--host", help="Bind host. Defaults to ARCHDRAFT_HOST or 127.0.0.1.")
    parser.add_argument("--port", type=int, help="Bind port. Defaults to ARCHDRAFT_PORT or 8000.")
    parser.add_argument("--reload", action="store_true", help="Enable uvicorn reload for local development.")
    return parser


def run(argv: Sequence[str] | None = None) -> None:
    """Entry point for ``archdraft-api`` console script."""
    import uvicorn

    args = _build_parser().parse_args(argv)
    settings = get_settings()
    uvicorn.run(
        "archdraft.api.app:app",
        host=args.host or settings.host,
        port=args.port or settings.port,
        reload=args.reload,
    )
