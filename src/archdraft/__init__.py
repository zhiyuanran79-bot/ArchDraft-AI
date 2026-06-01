"""ArchDraft-AI: AI-powered construction document generator."""

__version__ = "0.2.0"

# Core utilities
from archdraft.core.registry import SheetRegistry

# DXF infrastructure
from archdraft.dxf.writer import DXFWriter

# Rules
from archdraft.rules.engine import RuleEngine, get_default_engine
from archdraft.schemas import (
    BuildingElevation,
    BuildingModel,
    BuildingSection,
    DoorSchedule,
    Opening,
    Room,
    RoomFinishSchedule,
    StructuralElement,
    Wall,
    WindowSchedule,
)

# VLM
from archdraft.vlm.client import MockVLMClient, OpenAIVLMClient, VLMClient, get_vlm_client

# CLI entry points (lazy — import only when called)
# archdraft.cli.main  — archdraft CLI
# archdraft.api.app   — FastAPI server

__all__ = [
    "BuildingElevation",
    "BuildingModel",
    "BuildingSection",
    "DXFWriter",
    "DoorSchedule",
    "MockVLMClient",
    "OpenAIVLMClient",
    "Opening",
    "Room",
    "RoomFinishSchedule",
    "RuleEngine",
    "SheetRegistry",
    "StructuralElement",
    "VLMClient",
    "Wall",
    "WindowSchedule",
    "get_default_engine",
    "get_vlm_client",
]
