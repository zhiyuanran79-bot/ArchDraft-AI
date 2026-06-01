"""ArchDraft-AI CLI — generate construction drawing sets from building models."""

import json
import os
import sys

import click

from archdraft.core.logging import get_logger, setup_logging
from archdraft.core.registry import SheetRegistry
from archdraft.schemas import BuildingModel

logger = get_logger(__name__)

_ASSUMPTIONS = [
    "Slab thickness assumed 150mm — verify against structural design",
    "Floor-to-floor height assumed 3000mm unless specified",
    "Foundation depth assumed 1200mm — verify with geotechnical report",
    "No structural columns modeled — add per structural engineer's design",
    "Roof pitch assumed 25° — adjust per local climate and code",
    "Door swing directions defaulted — verify against egress requirements",
    "MEP penetrations and fixtures not shown — coordinate with MEP drawings",
]


def _load_model(json_path: str | None, building_type: str | None) -> BuildingModel:
    if json_path:
        logger.info("Loading building model from %s", json_path)
        with open(json_path) as f:
            data = json.load(f)
        return BuildingModel.model_validate(data)
    return _builtin_example(building_type or "residential")


def _render_png(sheet_id: str, path: str) -> None:
    from ezdxf import recover
    from ezdxf.addons.drawing import matplotlib as dxf_plt
    from ezdxf.addons.drawing.config import Configuration, LineweightPolicy

    doc, _ = recover.readfile(path)
    png_path = path.replace(".dxf", ".png")
    config = Configuration(
        lineweight_scaling=8.0, lineweight_policy=LineweightPolicy.ABSOLUTE
    )
    dxf_plt.qsave(
        doc.modelspace(),
        png_path,
        dpi=500,
        backend="agg",
        bg="#FFFFFF",
        fg="#000000",
        config=config,
        size_inches=(16, 11),
    )
    logger.info("  [PNG] %s: %s (%d KB)", sheet_id, png_path, os.path.getsize(png_path) // 1024)


def _render_svg(sheet_id: str, path: str) -> None:
    import xml.etree.ElementTree as ET

    from ezdxf import recover
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import Configuration, LineweightPolicy
    from ezdxf.addons.drawing.layout import Margins, Page, PageAlignment, Settings, Units
    from ezdxf.addons.drawing.svg import SVGRenderBackend

    doc, _ = recover.readfile(path)
    page = Page(841, 594, units=Units.mm, margins=Margins.all(10))
    settings = Settings(fit_page=True, page_alignment=PageAlignment.MIDDLE_CENTER)
    config = Configuration(lineweight_scaling=5.0, lineweight_policy=LineweightPolicy.ABSOLUTE)
    backend = SVGRenderBackend(page, settings)
    ctx = RenderContext(doc)
    fe = Frontend(ctx, backend, config=config)
    fe.draw_layout(doc.modelspace(), finalize=True)
    backend.finalize()
    root = backend.get_xml_root_element()
    svg_path = path.replace(".dxf", ".svg")
    with open(svg_path, "w") as f:
        f.write('<?xml version="1.0"?>\n' + ET.tostring(root, encoding="unicode"))
    logger.info("  [SVG] %s: %s (%d KB)", sheet_id, svg_path, os.path.getsize(svg_path) // 1024)


# ── Click commands ──────────────────────────────────────────────────────────────


@click.group()
@click.option("--verbose", "-v", is_flag=True, help="Enable debug logging")
@click.option("--json-logs", is_flag=True, help="Output structured JSON logs")
def cli(verbose: bool, json_logs: bool) -> None:
    """ArchDraft-AI: AI-powered construction document generator.

    Generate DXF construction drawing sets from JSON building models or
    built-in examples.
    """
    level = "DEBUG" if verbose else "INFO"
    setup_logging(level, json_format=json_logs)


@cli.command()
@click.option(
    "--json", "-j", "json_path",
    type=click.Path(exists=True, dir_okay=False),
    help="Path to BuildingModel JSON file",
)
@click.option(
    "--type", "building_type",
    type=click.Choice(["residential", "commercial", "industrial"]),
    help="Generate from built-in example",
)
@click.option("--output", "-o", default="./output", show_default=True, help="Output directory")
@click.option("--full", is_flag=True, help="Generate full set (arch + struct + MEP)")
@click.option("--png", is_flag=True, help="Render PNG previews for all sheets")
@click.option("--svg", is_flag=True, help="Render SVG previews for all sheets")
def generate(json_path: str | None, building_type: str | None, output: str, full: bool, png: bool, svg: bool) -> None:
    """Generate a construction drawing set."""
    if not json_path and not building_type:
        click.echo("Error: Either --json or --type is required.", err=True)
        sys.exit(1)

    model = _load_model(json_path, building_type)
    job_id = os.path.basename(output.rstrip("/"))
    os.makedirs(output, exist_ok=True)
    logger.info("Generating construction document set to %s/", output)

    registry = SheetRegistry.with_defaults()
    sheet_ids = list(registry._generators.keys()) if full else [k for k in registry._generators if k.startswith("A-")]

    sub = registry.by_ids(*sheet_ids)
    results = sub.generate_all(model, output, job_id)

    for sid in sorted(results):
        p = results[sid]
        status = "✓" if p and os.path.exists(p) else "✗"
        logger.info("  [%s] %s: %s", status, sid, p)

    logger.info("Total: %d sheets generated to %s/", len(results), output)
    click.echo(f"Total: {len(results)} sheets generated to {output}/")

    if png:
        for sid, path in sorted(results.items()):
            if path and os.path.exists(path):
                try:
                    _render_png(sid, path)
                except Exception as e:  # noqa: BLE001
                    logger.warning("  [PNG] %s failed: %s", sid, e)

    if svg:
        for sid, path in sorted(results.items()):
            if path and os.path.exists(path):
                try:
                    _render_svg(sid, path)
                except Exception as e:  # noqa: BLE001
                    logger.warning("  [SVG] %s failed: %s", sid, e)

    click.echo("\nAssumptions made (review required):")
    for a in _ASSUMPTIONS:
        click.echo(f"  - {a}")


@cli.command()
@click.argument("json_path", type=click.Path(exists=True, dir_okay=False))
@click.option("--output", "-o", default="./output", show_default=True, help="Output directory")
@click.option("--sheets", "-s", multiple=True, help="Specific sheet IDs to generate (e.g. A-101 A-301)")
def preview(json_path: str, output: str, sheets: tuple[str, ...]) -> None:
    """Generate PNG previews for specific sheets from an existing DXF set."""
    model = _load_model(json_path, None)
    job_id = os.path.basename(output.rstrip("/"))
    os.makedirs(output, exist_ok=True)

    registry = SheetRegistry.with_defaults()
    sub = registry.by_ids(*(sheets or list(registry._generators.keys())))
    results = sub.generate_all(model, output, job_id)

    for sid, path in sorted(results.items()):
        if path and os.path.exists(path):
            try:
                _render_png(sid, path)
            except Exception as e:  # noqa: BLE001
                logger.warning("  [PNG] %s failed: %s", sid, e)


# ── Built-in example models ─────────────────────────────────────────────────────


def _builtin_example(typ: str) -> BuildingModel:
    """Return a realistic BuildingModel for demo purposes."""
    from archdraft.schemas import (
        BuildingType,
        FinishMaterial,
        Opening,
        OpeningKind,
        Room,
        Wall,
        WallMaterial,
        WallType,
    )

    def wall(
        wall_id: str,
        wall_type: WallType,
        material: WallMaterial,
        thickness_mm: float,
        start: tuple[float, float],
        end: tuple[float, float],
        height_mm: float = 3000,
    ) -> Wall:
        return Wall.model_validate(
            {
                "id": wall_id,
                "type": wall_type,
                "material": material,
                "thickness_mm": thickness_mm,
                "height_mm": height_mm,
                "from": start,
                "to": end,
            }
        )

    if typ == "residential":
        return BuildingModel(
            building_type=BuildingType.RESIDENTIAL, building_name="NHG LANEY HOUSE — UNIT 106/206",
            floors=1, scale="1:100",
            rooms=[
                Room(id="R1", name="Living+Dining", area_m2=31.3, doors=2, windows=2, floor_finish=FinishMaterial.HARDWOOD, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R2", name="Master_Bedroom", area_m2=15.0, doors=1, windows=1, floor_finish=FinishMaterial.HARDWOOD, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R3", name="Bedroom_2", area_m2=12.9, doors=1, windows=1, floor_finish=FinishMaterial.CARPET, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R4", name="Kitchen", area_m2=8.4, doors=1, windows=1, floor_finish=FinishMaterial.TILE, wall_finish=FinishMaterial.TILE, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R5", name="Bathroom", area_m2=5.0, doors=1, windows=1, floor_finish=FinishMaterial.TILE, wall_finish=FinishMaterial.TILE, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R6", name="Entry_Hall", area_m2=4.4, doors=2, windows=0, floor_finish=FinishMaterial.TILE, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
            ],
            walls=[
                wall("W1", WallType.EXTERNAL, WallMaterial.BRICK, 240, (0, 0), (11000, 0)),
                wall("W2", WallType.EXTERNAL, WallMaterial.BRICK, 240, (11000, 0), (11000, 7000)),
                wall("W3", WallType.EXTERNAL, WallMaterial.BRICK, 240, (11000, 7000), (0, 7000)),
                wall("W4", WallType.EXTERNAL, WallMaterial.BRICK, 240, (0, 7000), (0, 0)),
                wall("W5", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (5900, 0), (5900, 7000)),
                wall("W6", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (5900, 3500), (10200, 3500)),
                wall("W7", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (9800, 200), (9800, 3500)),
                wall("W8", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (9800, 2000), (11000, 2000)),
                wall("W9", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (0, 5300), (4400, 5300)),
            ],
            openings=[
                Opening(id="D1", kind=OpeningKind.DOOR, wall_id="W1", width_mm=1000, height_mm=2100, offset_mm=2000, tag="D-01", fire_rating="FD30"),
                Opening(id="D2", kind=OpeningKind.DOOR, wall_id="W5", width_mm=900, height_mm=2100, offset_mm=3800, tag="D-02"),
                Opening(id="D3", kind=OpeningKind.DOOR, wall_id="W5", width_mm=900, height_mm=2100, offset_mm=2200, tag="D-03"),
                Opening(id="D4", kind=OpeningKind.DOOR, wall_id="W7", width_mm=800, height_mm=2100, offset_mm=500, tag="D-04"),
                Opening(id="D5", kind=OpeningKind.DOOR, wall_id="W9", width_mm=900, height_mm=2100, offset_mm=1500, tag="D-05"),
                Opening(id="WIN1", kind=OpeningKind.WINDOW, wall_id="W2", width_mm=1800, height_mm=1200, sill_height_mm=900, offset_mm=1000, tag="W-01"),
                Opening(id="WIN2", kind=OpeningKind.WINDOW, wall_id="W2", width_mm=1500, height_mm=1200, sill_height_mm=900, offset_mm=4500, tag="W-02"),
                Opening(id="WIN3", kind=OpeningKind.WINDOW, wall_id="W3", width_mm=1800, height_mm=1200, sill_height_mm=900, offset_mm=2500, tag="W-03"),
                Opening(id="WIN4", kind=OpeningKind.WINDOW, wall_id="W4", width_mm=1500, height_mm=1200, sill_height_mm=900, offset_mm=800, tag="W-04"),
                Opening(id="WIN5", kind=OpeningKind.WINDOW, wall_id="W4", width_mm=1200, height_mm=1200, sill_height_mm=900, offset_mm=3500, tag="W-05"),
                Opening(id="WIN6", kind=OpeningKind.WINDOW, wall_id="W8", width_mm=800, height_mm=600, sill_height_mm=1500, offset_mm=600, tag="W-06"),
            ],
        )
    elif typ == "commercial":
        return BuildingModel(
            building_type=BuildingType.COMMERCIAL, building_name="OFFICE TENANT FIT-OUT",
            floors=1, scale="1:100",
            rooms=[
                Room(id="R1", name="Open_Office", area_m2=72, doors=2, windows=4, floor_finish=FinishMaterial.CARPET, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R2", name="Reception", area_m2=18, doors=1, windows=2, floor_finish=FinishMaterial.TILE, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R3", name="Meeting_Room", area_m2=24, doors=1, windows=1, floor_finish=FinishMaterial.CARPET, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R4", name="Kitchenette", area_m2=10, doors=1, windows=1, floor_finish=FinishMaterial.VINYL, wall_finish=FinishMaterial.TILE, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
            ],
            walls=[
                wall("W1", WallType.EXTERNAL, WallMaterial.CMU, 240, (0, 0), (12000, 0), 3500),
                wall("W2", WallType.EXTERNAL, WallMaterial.CMU, 240, (12000, 0), (12000, 9000), 3500),
                wall("W3", WallType.EXTERNAL, WallMaterial.CMU, 240, (12000, 9000), (0, 9000), 3500),
                wall("W4", WallType.EXTERNAL, WallMaterial.CMU, 240, (0, 9000), (0, 0), 3500),
                wall("W5", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (0, 3000), (4000, 3000), 3500),
                wall("W6", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (8000, 3000), (12000, 3000), 3500),
            ],
            openings=[
                Opening(id="D1", kind=OpeningKind.DOOR, wall_id="W1", width_mm=1500, height_mm=2100, offset_mm=2000, tag="D-01"),
                Opening(id="D2", kind=OpeningKind.DOOR, wall_id="W5", width_mm=900, height_mm=2100, offset_mm=1500, tag="D-02"),
                Opening(id="D3", kind=OpeningKind.DOOR, wall_id="W6", width_mm=900, height_mm=2100, offset_mm=1500, tag="D-03"),
                Opening(id="WIN1", kind=OpeningKind.WINDOW, wall_id="W2", width_mm=2000, height_mm=1500, sill_height_mm=900, offset_mm=1000, tag="W-01"),
                Opening(id="WIN2", kind=OpeningKind.WINDOW, wall_id="W2", width_mm=2000, height_mm=1500, sill_height_mm=900, offset_mm=5000, tag="W-02"),
                Opening(id="WIN3", kind=OpeningKind.WINDOW, wall_id="W3", width_mm=2000, height_mm=1500, sill_height_mm=900, offset_mm=1000, tag="W-03"),
                Opening(id="WIN4", kind=OpeningKind.WINDOW, wall_id="W3", width_mm=2000, height_mm=1500, sill_height_mm=900, offset_mm=5000, tag="W-04"),
            ],
        )
    else:  # industrial
        return BuildingModel(
            building_type=BuildingType.INDUSTRIAL, building_name="WAREHOUSE UNIT 3A",
            floors=1, scale="1:200",
            rooms=[
                Room(id="R1", name="Warehouse", area_m2=120, doors=2, windows=3, floor_finish=FinishMaterial.CONCRETE, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
                Room(id="R2", name="Office", area_m2=20, doors=1, windows=1, floor_finish=FinishMaterial.VINYL, wall_finish=FinishMaterial.PAINT, ceiling_finish=FinishMaterial.GYPSUM_BOARD),
            ],
            walls=[
                wall("W1", WallType.EXTERNAL, WallMaterial.STEEL_FRAME, 300, (0, 0), (15000, 0), 6000),
                wall("W2", WallType.EXTERNAL, WallMaterial.STEEL_FRAME, 300, (15000, 0), (15000, 10000), 6000),
                wall("W3", WallType.EXTERNAL, WallMaterial.STEEL_FRAME, 300, (15000, 10000), (0, 10000), 6000),
                wall("W4", WallType.EXTERNAL, WallMaterial.STEEL_FRAME, 300, (0, 10000), (0, 0), 6000),
                wall("W5", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (5000, 7000), (5000, 10000)),
                wall("W6", WallType.INTERNAL, WallMaterial.TIMBER_FRAME, 120, (0, 7000), (5000, 7000)),
            ],
            openings=[
                Opening(id="D1", kind=OpeningKind.DOOR, wall_id="W1", width_mm=3000, height_mm=4000, offset_mm=4000, tag="D-01"),
                Opening(id="D2", kind=OpeningKind.DOOR, wall_id="W5", width_mm=900, height_mm=2100, offset_mm=500, tag="D-02"),
                Opening(id="WIN1", kind=OpeningKind.WINDOW, wall_id="W2", width_mm=1800, height_mm=1200, sill_height_mm=1200, offset_mm=2000, tag="W-01"),
                Opening(id="WIN2", kind=OpeningKind.WINDOW, wall_id="W3", width_mm=1800, height_mm=1200, sill_height_mm=1200, offset_mm=3000, tag="W-02"),
            ],
        )
