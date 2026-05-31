"""Base sheet generator ABC — optionally subclass for class-based generators."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from archdraft.schemas import BuildingModel
    from archdraft.dxf.writer import DXFWriter


class BaseSheetGenerator(ABC):
    """Optional base class for sheet generators.

    You can also use plain functions matching ``SheetGenerator`` —
    this class is provided for generators that benefit from shared state
    or configuration.
    """

    def __init__(self, model: BuildingModel, output_dir: str, job_id: str) -> None:
        self.model = model
        self.output_dir = output_dir
        self.job_id = job_id

    @abstractmethod
    def generate(self, writer: DXFWriter) -> dict[str, str] | str | None:
        """Produce one or more sheets.

        Args:
            writer: A pre-configured DXFWriter (layers/linetypes already set up).

        Returns:
            A dict of {sheet_id: filepath}, a single filepath string, or None.
        """
