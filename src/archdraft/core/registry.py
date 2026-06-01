"""Sheet registry — extensible generator registration / lookup engine."""

from __future__ import annotations

from typing import TYPE_CHECKING

from archdraft.core.errors import GenerationError
from archdraft.core.logging import get_logger

logger = get_logger(__name__)

if TYPE_CHECKING:
    from collections.abc import Callable

    from archdraft.schemas import BuildingModel

    SheetGenerator = Callable[[BuildingModel, str, str], dict[str, str] | str | None]
    """Signature: (model, output_dir, job_id) -> dict of {sheet_id: filepath} or a single path."""


class SheetRegistry:
    """Mapping of sheet IDs to generator callables.

    Usage::

        registry = SheetRegistry.with_defaults()
        for sheet_id, path in registry.architectural().generate_all(model, out, "job1"):
            ...
    """

    def __init__(self) -> None:
        self._generators: dict[str, SheetGenerator] = {}

    def register(self, sheet_id: str, generator: SheetGenerator) -> None:
        """Register a generator for *sheet_id*."""
        self._generators[sheet_id] = generator

    def get(self, sheet_id: str) -> SheetGenerator | None:
        """Look up a generator by sheet ID."""
        return self._generators.get(sheet_id)

    def by_ids(self, *ids: str) -> SheetRegistry:
        """Return a sub-registry containing only the requested sheet IDs."""
        sub = SheetRegistry()
        for sid in ids:
            if sid in self._generators:
                sub._generators[sid] = self._generators[sid]
        return sub

    def architectural(self) -> SheetRegistry:
        """Sub-registry of architectural sheet IDs (A-xxx)."""
        return self.by_ids(
            *(sid for sid in self._generators if sid.startswith("A-"))
        )

    def structural(self) -> SheetRegistry:
        """Sub-registry of structural sheet IDs (S-xxx)."""
        return self.by_ids(
            *(sid for sid in self._generators if sid.startswith("S-"))
        )

    def mep(self) -> SheetRegistry:
        """Sub-registry of MEP sheet IDs (M-xxx or E-xxx)."""
        return self.by_ids(
            *(sid for sid in self._generators if sid.startswith(("M-", "E-")))
        )

    def all(self) -> SheetRegistry:
        """Return a copy of the full registry."""
        return self.by_ids(*self._generators.keys())

    def generate_all(
        self,
        model: BuildingModel,
        output_dir: str,
        job_id: str,
        strict: bool = False,
    ) -> dict[str, str]:
        """Run every registered generator. Returns {sheet_id: filepath}."""
        results: dict[str, str] = {}
        for sid, gen in self._generators.items():
            try:
                result = gen(model, output_dir, job_id)
            except Exception as e:
                if strict:
                    raise GenerationError(sid, "generation failed", e) from e
                logger.exception("Sheet %s generation failed; skipping", sid)
                continue
            if isinstance(result, dict):
                results.update(result)
            elif isinstance(result, str):
                results[sid] = result
        return results

    @staticmethod
    def with_defaults() -> SheetRegistry:
        """Build a registry with the built-in sheet generators.

        Lazy-imports each generator to avoid circular imports at
        package-init time.
        """
        from archdraft.sheets.details import generate_details
        from archdraft.sheets.elevations import generate_elevations
        from archdraft.sheets.mep import generate_mep
        from archdraft.sheets.plan import generate_floor_plan
        from archdraft.sheets.schedules import generate_schedules
        from archdraft.sheets.sections import generate_sections
        from archdraft.sheets.structural import generate_structural

        reg = SheetRegistry()
        reg.register("A-101", generate_floor_plan)
        reg.register("A-201", generate_elevations)
        reg.register("A-301", generate_sections)
        reg.register("A-601", generate_schedules)
        reg.register("A-501", generate_details)
        reg.register("S-101", generate_structural)
        reg.register("M-101", generate_mep)
        return reg
