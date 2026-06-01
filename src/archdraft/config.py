"""Runtime configuration and drafting constants for ArchDraft-AI."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path


def parse_bool(value: str | None) -> bool:
    """Parse common environment-style truthy values."""
    return value is not None and value.strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class ArchDraftSettings:
    """Production runtime settings loaded from environment variables."""

    output_dir: Path = Path(tempfile.gettempdir()) / "archdraft"
    cors_origins: list[str] | None = None
    host: str = "127.0.0.1"
    port: int = 8000
    strict_generation: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "output_dir", Path(self.output_dir).expanduser())
        object.__setattr__(self, "cors_origins", list(self.cors_origins or []))

    def job_output_dir(self, job_id: str) -> Path:
        """Return the output directory for a validated job ID."""
        return self.output_dir / job_id


def get_settings() -> ArchDraftSettings:
    """Load settings from process environment."""
    return ArchDraftSettings(
        output_dir=Path(os.environ.get("ARCHDRAFT_OUTPUT_DIR", Path(tempfile.gettempdir()) / "archdraft")),
        cors_origins=_parse_csv(os.environ.get("ARCHDRAFT_CORS_ORIGINS")),
        host=os.environ.get("ARCHDRAFT_HOST", "127.0.0.1"),
        port=int(os.environ.get("ARCHDRAFT_PORT", "8000")),
        strict_generation=parse_bool(os.environ.get("ARCHDRAFT_STRICT_GENERATION")),
    )


# ── Sheet geometry ───────────────────────────────────────────────────
SHEET_A3_W = 420
SHEET_A3_H = 297
SHEET_A2_W = 594
SHEET_A2_H = 420
SHEET_A1_W = 841
SHEET_A1_H = 594
SHEET_W = SHEET_A1_W
SHEET_H = SHEET_A1_H
MARGIN = 10
TITLE_BLOCK_H = 50
TEXT_LEADER = 200

# ── Plan layout defaults ────────────────────────────────────────────
PLAN_ORIGIN_X = 200
PLAN_ORIGIN_Y = 120
PLAN_SHIFT_X = 20000
PLAN_SHIFT_Y = 15000
PLAN_SPACING_X = 25000
PLAN_SPACING_Y = 20000

# ── Structural defaults ─────────────────────────────────────────────
COL_SIZE = 240
FOOTING_SIZE = 600
BEAM_W = 200
SLAB_THK = 150

# ── Dimension style ─────────────────────────────────────────────────
DIM_TICK = 2.0
DIM_OFFSET = 800
DIM_TIER = 800
DIM_WITNESS = 200
DIM_TEXT_OFF = 350

# ── Symbol sizes ────────────────────────────────────────────────────
SECTION_MARK_R = 6.0
ELEV_MARK_R = 6.0
GRID_BUBBLE_R = 4.0
NORTH_ARROW_R = 12.0

# ── Scale factors ───────────────────────────────────────────────────
SCALE_100 = 100
SCALE_50 = 50
SCALE_200 = 200
DEFAULT_SCALE = SCALE_100

# ── Drawing borders / offsets ───────────────────────────────────────
BORDER_OFFSET = 15
TITLE_BLOCK_GAP = 5
TITLE_BLOCK_COLS = [50, 120, 200, 320, 400]
TITLE_BLOCK_ROWS = [10, 20, 30, 40]

# ── Text defaults ───────────────────────────────────────────────────
TEXT_GENERAL = 2.5
TEXT_DIM = 2.5
TEXT_ROOM = 3.5
TEXT_TITLE_L = 6.0
TEXT_TITLE_M = 5.0
TEXT_TITLE_S = 3.5
