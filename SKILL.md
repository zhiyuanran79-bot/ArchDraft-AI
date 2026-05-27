# ArchDraft-AI

AI-assisted architectural construction document generation. Converts building descriptions (JSON models or floor plan images via VLM) into professional-grade DXF construction drawing sets following AIA/NCS and GB/T standards.

## Trigger

Use this skill when users ask to:
- Generate architectural floor plans, elevations, sections, or details
- Create DXF/DWG CAD files from building descriptions
- Produce construction drawing sets (CD sets)
- Convert floor plan images to CAD drawings
- Generate door/window schedules or room finish schedules

## Supported Sheet Types (NCS Numbering)

| Sheet | Title | Scale | Description |
|-------|-------|-------|-------------|
| A-101 | Ground Floor Plan | 1:100 | Full floor plan with walls, openings, rooms, axis grid, dimensions, notes |
| A-201 | Exterior Elevations | 1:100 | N/S/E/W elevations with grade lines, roof, height callouts |
| A-301 | Building Section | 1:100 | Cross-section showing foundation, structure, floors, roof |
| A-501 | Wall Section Detail | 1:20 | Full assembly: brick veneer → cavity → insulation → sheathing → stud → gypsum |
| A-502 | Foundation Detail | 1:20 | Footing, stem wall, slab-on-grade, DPC, drain, waterproofing |
| A-504 | Roof Eave Detail | 1:20 | Rafter, fascia, soffit, gutter, roof assembly |
| A-505 | Stair Detail | 1:50 | Stair section with risers/treads, landing, handrail + plan view |
| A-601 | Schedules | — | Door schedule, window schedule, room finish schedule tables |

## Usage

### CLI

```bash
# Generate from built-in example
python -m archdraft.generate --type residential --output ./output --png

# Generate from custom JSON model
python -m archdraft.generate --json my_building.json --output ./output --png

# Generate specific sheets only
python -m archdraft.generate --type commercial --sheets A-101 A-201 A-301 --output ./output

# Generate detail sheets only
python -m archdraft.generate --type residential --detail-only --output ./details
```

### Python API

```python
from archdraft.schemas import BuildingModel, Room, Wall, Opening
from archdraft.writer import generate_construction_docs
from archdraft.detail_writer import draw_wall_section

# Build or load model
model = BuildingModel(
    building_type="residential",
    building_name="My Project",
    floors=1,
    rooms=[Room(id="R1", name="Living", area_m2=30, floor_finish="hardwood")],
    walls=[Wall(id="W1", type="external", material="brick", thickness_mm=240, from_=[0,0], to=[10000,0])],
    openings=[...],
)

# Generate full CD set
result = generate_construction_docs(model, "./output", "job-001")

# Generate a specific detail
from archdraft.writer import DXFWriter
writer = DXFWriter()
path = draw_wall_section(writer, model, "./output", "job-001")
writer.save(path)
```

## Building Model Schema

The `BuildingModel` is the canonical data structure. Key fields:

```python
BuildingModel(
    building_type: "residential" | "commercial" | "industrial"
    building_name: str
    floors: int
    scale: str = "1:100"
    rooms: list[Room]           # id, name, area_m2, finishes
    walls: list[Wall]           # id, type, material, thickness_mm, from/to coords
    openings: list[Opening]     # id, kind (door/window), wall_id, dimensions, tag
    structural_elements: list   # columns, beams, joists, footings, slabs
    plumbing_fixtures: list     # toilets, sinks, showers, etc.
    electrical_fixtures: list   # outlets, lights, switches, panels
    elevations: list            # BuildingElevation per face (N/S/E/W)
    sections: list              # BuildingSection with cut_line, depths
    door_schedule: DoorSchedule
    window_schedule: WindowSchedule
    room_finish_schedule: RoomFinishSchedule
)
```

## Standards Implemented

- **AIA CAD Layer Guidelines (NCS v5)**: 36 standard layers with discipline-major-minor naming
- **GB/T 50001-2017**: Chinese architectural drafting standard (dimension styles, line weights)
- **ISO 128**: Technical drawing line types (CONTINUOUS, DASHED, DASHDOT, HIDDEN, PHANTOM, CENTER)
- **Material hatches**: concrete (cross), brick (horizontal), earth (diagonal), insulation (cross 30°), timber (diagonal 30°), steel (cross 1mm), gypsum (cross 5mm)

## VLM Integration (Image → DXF)

The skill includes a VLM pipeline (`vlm_prompt.py` + `vlm_client.py`) for extracting building models from floor plan images:

1. User provides a floor plan image (photo, rendering, sketch)
2. VLM analyzes image and extracts structured BuildingModel JSON
3. JSON is validated against Pydantic schema
4. Construction drawing set is generated from validated model

Configure via environment variables:
```bash
export VLM_MODE=real                    # "mock" or "real"
export VLM_BASE_URL=https://api.openai.com/v1
export VLM_API_KEY=sk-...
export VLM_MODEL=gpt-4o
```

## Customization: Rule Packs

All drafting standards are defined in `archdraft/rules/pack_v0.yaml`. Create a copy to customize:

- Layer colors, linetypes, lineweights
- Text heights per annotation type
- Wall types and thicknesses
- Material hatch patterns
- Sheet sizes and title block layout
- Dimension style (tick size, offsets, tier spacing)

## Limitations & Disclaimers

**AI-generated construction documents are NOT suitable for direct construction use.** Every sheet includes:
- "AI-GENERATED DRAFT — PROFESSIONAL REVIEW REQUIRED"
- Standard general notes about dimensional verification and code compliance

Missing from current implementation (requires professional engineering):
- Structural reinforcement details (rebar schedules, lap splices)
- MEP coordination drawings (ductwork, piping, conduit)
- Seismic/wind lateral design
- Fire-rated assembly certifications
- Energy code compliance calculations
- Site-specific geotechnical adaptations
- Accessibility (ADA/ANSI) clearance verification
