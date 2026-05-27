#!/usr/bin/env python3
"""ArchDraft-AI CLI — generate construction drawing sets from building models.

Usage:
    python -m archdraft.generate --json examples/nhg_laney_house.json --output ./output
    python -m archdraft.generate --type residential --output ./output
"""

import argparse, json, os, sys

from .schemas import BuildingModel
from .writer import generate_construction_docs, DXFWriter
from .detail_writer import (
    draw_wall_section, draw_foundation_detail, draw_roof_eave_detail, draw_stair_detail,
)


def main():
    parser = argparse.ArgumentParser(description="ArchDraft-AI Construction Document Generator")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--json", help="Path to BuildingModel JSON file")
    group.add_argument("--type", choices=["residential", "commercial", "industrial"], help="Generate from built-in example")
    parser.add_argument("--output", "-o", default="./output", help="Output directory (default: ./output)")
    parser.add_argument("--sheets", nargs="+",
                        default=["A-101", "A-201", "A-301", "A-501", "A-502", "A-504", "A-505", "A-601"],
                        help="Sheets to generate (default: all 8 sheets)")
    parser.add_argument("--detail-only", action="store_true", help="Generate only detail sheets (A-5xx)")
    parser.add_argument("--png", action="store_true", help="Render PNG previews for all sheets")
    args = parser.parse_args()

    if args.json:
        print(f"Loading building model from {args.json} ...")
        with open(args.json) as f:
            data = json.load(f)
        model = BuildingModel.model_validate(data)
    else:
        print(f"Generating {args.type} example model ...")
        model = _builtin_example(args.type)

    job_id = os.path.basename(args.output.rstrip("/"))
    print(f"\nGenerating construction document set to {args.output}/\n")

    result = generate_construction_docs(model, args.output, job_id)

    # Generate detail sheets
    if any(s in args.sheets for s in ["A-501", "A-502", "A-504", "A-505"]):
        print("Generating construction details (1:20 scale)...")
        for sheet_id, draw_func in [
            ("A-501", draw_wall_section),
            ("A-502", draw_foundation_detail),
            ("A-504", draw_roof_eave_detail),
            ("A-505", draw_stair_detail),
        ]:
            if sheet_id in args.sheets:
                try:
                    writer = DXFWriter()
                    path = draw_func(writer, model, args.output, job_id)
                    result["sheets"][sheet_id] = path
                    print(f"  [✓] {sheet_id}: {path}")
                except Exception as e:
                    print(f"  [✗] {sheet_id}: {e}")

    print("Sheets generated:")
    for sheet_id, path in sorted(result["sheets"].items()):
        exists = "✓" if path and os.path.exists(path) else "✗"
        print(f"  [{exists}] {sheet_id}: {path}")
    print(f"\nJSON model:      {result['json_path']}")
    print(f"Review checklist: {result['checklist_path']}")

    # Render PNG previews
    if args.png:
        print("\nRendering PNG previews...")
        from ezdxf import recover
        from ezdxf.addons.drawing import matplotlib as dxf_preview
        import os as _os
        for sheet_id, path in sorted(result["sheets"].items()):
            if path and _os.path.exists(path):
                try:
                    doc, auditor = recover.readfile(path)
                    out = path.replace('.dxf', '.png')
                    dxf_preview.qsave(doc.modelspace(), out, dpi=150, backend='agg',
                                      bg='#FFFFFF', fg='#000000', size_inches=(16, 11))
                    print(f"  [✓] {sheet_id} PNG: {out}")
                except Exception as e:
                    print(f"  [✗] {sheet_id} PNG: {e}")

    assumptions = [
        "Slab thickness assumed 150mm — verify against structural design",
        "Floor-to-floor height assumed 3000mm unless specified",
        "Foundation depth assumed 1200mm — verify with geotechnical report",
        "No structural columns modeled — add per structural engineer's design",
        "Roof pitch assumed 25° — adjust per local climate and code",
        "Door swing directions defaulted — verify against egress requirements",
        "MEP penetrations and fixtures not shown — coordinate with MEP drawings",
    ]
    print("\nAssumptions made (review required):")
    for a in assumptions:
        print(f"  - {a}")


def _builtin_example(typ):
    """Return a realistic BuildingModel for demo purposes."""
    from .schemas import Room, Wall, Opening, StructuralElement, BuildingSection, SectionCut

    if typ == "residential":
        return BuildingModel(
            building_type="residential", building_name="NHG LANEY HOUSE — UNIT 106/206",
            floors=1, scale="1:100",
            rooms=[
                Room(id="R1", name="Living+Dining", area_m2=31.3, doors=2, windows=2, floor_finish="hardwood", wall_finish="paint", ceiling_finish="gypsum_board"),
                Room(id="R2", name="Master_Bedroom", area_m2=15.0, doors=1, windows=1, floor_finish="hardwood", wall_finish="paint", ceiling_finish="gypsum_board"),
                Room(id="R3", name="Bedroom_2", area_m2=12.9, doors=1, windows=1, floor_finish="carpet", wall_finish="paint", ceiling_finish="gypsum_board"),
                Room(id="R4", name="Kitchen", area_m2=8.4, doors=1, windows=1, floor_finish="tile", wall_finish="tile", ceiling_finish="gypsum_board"),
                Room(id="R5", name="Bathroom", area_m2=5.0, doors=1, windows=1, floor_finish="tile", wall_finish="tile", ceiling_finish="gypsum_board"),
                Room(id="R6", name="Entry_Hall", area_m2=4.4, doors=2, windows=0, floor_finish="tile", wall_finish="paint", ceiling_finish="gypsum_board"),
            ],
            walls=[
                Wall(id="W1", type="external", material="brick", thickness_mm=240, height_mm=3000, from_=[0, 0], to=[11000, 0]),
                Wall(id="W2", type="external", material="brick", thickness_mm=240, height_mm=3000, from_=[11000, 0], to=[11000, 7000]),
                Wall(id="W3", type="external", material="brick", thickness_mm=240, height_mm=3000, from_=[11000, 7000], to=[0, 7000]),
                Wall(id="W4", type="external", material="brick", thickness_mm=240, height_mm=3000, from_=[0, 7000], to=[0, 0]),
                Wall(id="W5", type="internal", material="timber_frame", thickness_mm=120, height_mm=3000, from_=[5900, 0], to=[5900, 7000]),
                Wall(id="W6", type="internal", material="timber_frame", thickness_mm=120, height_mm=3000, from_=[5900, 3500], to=[10200, 3500]),
                Wall(id="W7", type="internal", material="timber_frame", thickness_mm=120, height_mm=3000, from_=[9800, 200], to=[9800, 3500]),
                Wall(id="W8", type="internal", material="timber_frame", thickness_mm=120, height_mm=3000, from_=[9800, 2000], to=[11000, 2000]),
                Wall(id="W9", type="internal", material="timber_frame", thickness_mm=120, height_mm=3000, from_=[0, 5300], to=[4400, 5300]),
            ],
            openings=[
                Opening(id="D1", kind="door", wall_id="W1", width_mm=1000, height_mm=2100, offset_mm=2000, tag="D-01", fire_rating="FD30"),
                Opening(id="D2", kind="door", wall_id="W5", width_mm=900, height_mm=2100, offset_mm=3800, tag="D-02"),
                Opening(id="D3", kind="door", wall_id="W5", width_mm=900, height_mm=2100, offset_mm=2200, tag="D-03"),
                Opening(id="D4", kind="door", wall_id="W7", width_mm=800, height_mm=2100, offset_mm=500, tag="D-04"),
                Opening(id="D5", kind="door", wall_id="W9", width_mm=900, height_mm=2100, offset_mm=1500, tag="D-05"),
                Opening(id="WIN1", kind="window", wall_id="W2", width_mm=1800, height_mm=1200, sill_height_mm=900, offset_mm=1000, tag="W-01"),
                Opening(id="WIN2", kind="window", wall_id="W2", width_mm=1500, height_mm=1200, sill_height_mm=900, offset_mm=4500, tag="W-02"),
                Opening(id="WIN3", kind="window", wall_id="W3", width_mm=1800, height_mm=1200, sill_height_mm=900, offset_mm=2500, tag="W-03"),
                Opening(id="WIN4", kind="window", wall_id="W4", width_mm=1500, height_mm=1200, sill_height_mm=900, offset_mm=800, tag="W-04"),
                Opening(id="WIN5", kind="window", wall_id="W4", width_mm=1200, height_mm=1200, sill_height_mm=900, offset_mm=3500, tag="W-05"),
                Opening(id="WIN6", kind="window", wall_id="W8", width_mm=800, height_mm=600, sill_height_mm=1500, offset_mm=600, tag="W-06"),
            ],
            structural_elements=[
                StructuralElement(id="F1", type="footing", material="reinforced_concrete", width_mm=800, depth_mm=400, from_=[0, 0], to=[11000, 0]),
                StructuralElement(id="F2", type="footing", material="reinforced_concrete", width_mm=800, depth_mm=400, from_=[0, 7000], to=[11000, 7000]),
                StructuralElement(id="S1", type="slab", material="reinforced_concrete", width_mm=11000, depth_mm=150, from_=[0, 0], to=[11000, 7000]),
            ],
            sections=[BuildingSection(
                section=SectionCut(id="S1", label="A-A", cut_line=[(5500, -1000), (5500, 8000)], direction="east"),
                floor_count=1, floor_to_floor_mm=3000, foundation_depth_mm=1200,
                slab_thickness_mm=150, wall_thickness_mm=240, roof_type="gable",
                roof_pitch_deg=25, ridge_height_mm=5500,
            )],
        )

    elif typ == "commercial":
        return BuildingModel(
            building_type="commercial", building_name="OFFICE TENANT FIT-OUT",
            floors=1, scale="1:100",
            rooms=[
                Room(id="R1", name="Open_Office", area_m2=72, doors=2, windows=4, floor_finish="carpet", wall_finish="paint", ceiling_finish="gypsum_board"),
                Room(id="R2", name="Reception", area_m2=18, doors=1, windows=2, floor_finish="tile", wall_finish="paint", ceiling_finish="gypsum_board"),
                Room(id="R3", name="Meeting_Room", area_m2=24, doors=1, windows=1, floor_finish="carpet", wall_finish="paint", ceiling_finish="gypsum_board"),
                Room(id="R4", name="Kitchenette", area_m2=10, doors=1, windows=1, floor_finish="vinyl", wall_finish="tile", ceiling_finish="gypsum_board"),
            ],
            walls=[
                Wall(id="W1", type="external", material="cmu", thickness_mm=240, height_mm=3500, from_=[0, 0], to=[12000, 0]),
                Wall(id="W2", type="external", material="cmu", thickness_mm=240, height_mm=3500, from_=[12000, 0], to=[12000, 9000]),
                Wall(id="W3", type="external", material="cmu", thickness_mm=240, height_mm=3500, from_=[12000, 9000], to=[0, 9000]),
                Wall(id="W4", type="external", material="cmu", thickness_mm=240, height_mm=3500, from_=[0, 9000], to=[0, 0]),
                Wall(id="W5", type="internal", material="timber_frame", thickness_mm=120, height_mm=3500, from_=[0, 3000], to=[4000, 3000]),
                Wall(id="W6", type="internal", material="timber_frame", thickness_mm=120, height_mm=3500, from_=[8000, 3000], to=[12000, 3000]),
            ],
            openings=[
                Opening(id="D1", kind="door", wall_id="W1", width_mm=1500, height_mm=2100, offset_mm=2000, tag="D-01"),
                Opening(id="D2", kind="door", wall_id="W5", width_mm=900, height_mm=2100, offset_mm=1500, tag="D-02"),
                Opening(id="D3", kind="door", wall_id="W6", width_mm=900, height_mm=2100, offset_mm=1500, tag="D-03"),
                Opening(id="WIN1", kind="window", wall_id="W2", width_mm=2000, height_mm=1500, sill_height_mm=900, offset_mm=1000, tag="W-01"),
                Opening(id="WIN2", kind="window", wall_id="W2", width_mm=2000, height_mm=1500, sill_height_mm=900, offset_mm=5000, tag="W-02"),
                Opening(id="WIN3", kind="window", wall_id="W3", width_mm=2000, height_mm=1500, sill_height_mm=900, offset_mm=1000, tag="W-03"),
                Opening(id="WIN4", kind="window", wall_id="W3", width_mm=2000, height_mm=1500, sill_height_mm=900, offset_mm=5000, tag="W-04"),
            ],
            structural_elements=[
                StructuralElement(id="C1", type="column", material="steel", width_mm=200, depth_mm=200, from_=[0, 0], to=[0, 0]),
                StructuralElement(id="C2", type="column", material="steel", width_mm=200, depth_mm=200, from_=[12000, 0], to=[12000, 0]),
                StructuralElement(id="C3", type="column", material="steel", width_mm=200, depth_mm=200, from_=[0, 9000], to=[0, 9000]),
                StructuralElement(id="C4", type="column", material="steel", width_mm=200, depth_mm=200, from_=[12000, 9000], to=[12000, 9000]),
            ],
            sections=[BuildingSection(
                section=SectionCut(id="S1", label="B-B", cut_line=[(6000, -1000), (6000, 10000)], direction="east"),
                floor_count=1, floor_to_floor_mm=3500, foundation_depth_mm=1000,
                slab_thickness_mm=150, wall_thickness_mm=240, roof_type="flat",
                roof_pitch_deg=2, ridge_height_mm=4000,
            )],
        )

    else:  # industrial
        return BuildingModel(
            building_type="industrial", building_name="WAREHOUSE UNIT 3A",
            floors=1, scale="1:200",
            rooms=[
                Room(id="R1", name="Warehouse", area_m2=120, doors=2, windows=3, floor_finish="concrete", wall_finish="paint", ceiling_finish="gypsum_board"),
                Room(id="R2", name="Office", area_m2=20, doors=1, windows=1, floor_finish="vinyl", wall_finish="paint", ceiling_finish="gypsum_board"),
            ],
            walls=[
                Wall(id="W1", type="external", material="steel_frame", thickness_mm=300, height_mm=6000, from_=[0, 0], to=[15000, 0]),
                Wall(id="W2", type="external", material="steel_frame", thickness_mm=300, height_mm=6000, from_=[15000, 0], to=[15000, 10000]),
                Wall(id="W3", type="external", material="steel_frame", thickness_mm=300, height_mm=6000, from_=[15000, 10000], to=[0, 10000]),
                Wall(id="W4", type="external", material="steel_frame", thickness_mm=300, height_mm=6000, from_=[0, 10000], to=[0, 0]),
                Wall(id="W5", type="internal", material="timber_frame", thickness_mm=120, height_mm=3000, from_=[5000, 7000], to=[5000, 10000]),
                Wall(id="W6", type="internal", material="timber_frame", thickness_mm=120, height_mm=3000, from_=[0, 7000], to=[5000, 7000]),
            ],
            openings=[
                Opening(id="D1", kind="door", wall_id="W1", width_mm=3000, height_mm=4000, offset_mm=4000, tag="D-01"),
                Opening(id="D2", kind="door", wall_id="W5", width_mm=900, height_mm=2100, offset_mm=500, tag="D-02"),
                Opening(id="WIN1", kind="window", wall_id="W2", width_mm=1800, height_mm=1200, sill_height_mm=1200, offset_mm=2000, tag="W-01"),
                Opening(id="WIN2", kind="window", wall_id="W3", width_mm=1800, height_mm=1200, sill_height_mm=1200, offset_mm=3000, tag="W-02"),
            ],
            structural_elements=[
                StructuralElement(id="C1", type="column", material="steel", width_mm=300, depth_mm=300, from_=[0, 0], to=[0, 0]),
                StructuralElement(id="C2", type="column", material="steel", width_mm=300, depth_mm=300, from_=[7500, 0], to=[7500, 0]),
                StructuralElement(id="C3", type="column", material="steel", width_mm=300, depth_mm=300, from_=[15000, 0], to=[15000, 0]),
                StructuralElement(id="C4", type="column", material="steel", width_mm=300, depth_mm=300, from_=[0, 10000], to=[0, 10000]),
                StructuralElement(id="C5", type="column", material="steel", width_mm=300, depth_mm=300, from_=[7500, 10000], to=[7500, 10000]),
                StructuralElement(id="C6", type="column", material="steel", width_mm=300, depth_mm=300, from_=[15000, 10000], to=[15000, 10000]),
            ],
            sections=[BuildingSection(
                section=SectionCut(id="S1", label="C-C", cut_line=[(7500, -1000), (7500, 11000)], direction="east"),
                floor_count=1, floor_to_floor_mm=6000, foundation_depth_mm=1500,
                slab_thickness_mm=200, wall_thickness_mm=300, roof_type="gable",
                roof_pitch_deg=15, ridge_height_mm=9000,
            )],
        )


if __name__ == "__main__":
    main()
