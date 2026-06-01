# ArchDraft-AI

**AI-Powered Construction Document Generation** — Convert building descriptions or floor plan images into professional-grade DXF construction drawing sets.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)

## What It Does

ArchDraft-AI generates **production-quality construction drawing sets** (建施图 + 结施图) from structured building models or floor plan images analyzed by vision language models.

### Generated Sheets (12 per building type)

| Sheet | Title | Scale | Contents |
|-------|-------|-------|----------|
| **A-101** | Ground Floor Plan | 1:100 | Walls with poché, columns, doors/windows, axis grid, 4-tier dimensions, room labels with finishes, FFL markers, section/elevation markers, north arrow, graphic scale bar, wall type legend, 25 construction notes, symbol legend |
| **A-201** | Exterior Elevations | 1:100 | N/S/E/W elevations, grade lines, roof ridge/eave, height datums |
| **A-301** | Building Section | 1:100 | Foundation, slab, walls, roof structure, material hatches, level datums |
| **A-501** | Wall Section Detail | 1:20 | 6-layer assembly: brick veneer → cavity → insulation → sheathing → stud → gypsum |
| **A-502** | Foundation Detail | 1:20 | Strip footing, stem wall, DPC, drain, waterproofing, slab on grade |
| **A-504** | Roof Eave Detail | 1:20 | Rafter, fascia, vented soffit, gutter, roofing layers |
| **A-505** | Stair Detail | 1:50 | Section + plan, risers/treads, handrail, landing |
| **A-601** | Schedules | — | Door schedule, window schedule, room finish schedule |
| **S-101** | Foundation Plan | 1:100 | Strip footings, reinforcement notes, concrete specs |
| **S-201** | Column Layout | 1:100 | Column grid with KZ labels, reinforcement schedule table |
| **S-301** | Beam Layout | 1:100 | Beam centerlines, KL labels with reinforcement (2Φ18;2Φ18 Φ8@100/200) |
| **S-401** | Slab Plan | 1:100 | Slab outline, reinforcement direction, additional rebar notes |

## Quick Start

```bash
# Install for development
git clone https://github.com/yourname/ArchDraft-AI.git
cd ArchDraft-AI
python -m pip install -e ".[dev,api]"

# Generate an architectural drawing set
archdraft generate --type residential --output ./output

# Generate architectural + structural + MEP sheets
archdraft generate --type residential --output ./output --full

# Available types: residential, commercial, industrial
```

### API Runtime

```bash
# Local API server
ARCHDRAFT_OUTPUT_DIR=./output \
ARCHDRAFT_CORS_ORIGINS=http://localhost:3000 \
archdraft-api
```

Runtime settings:

| Variable | Default | Description |
|----------|---------|-------------|
| `ARCHDRAFT_OUTPUT_DIR` | system temp `archdraft` directory | Base directory for generated API outputs |
| `ARCHDRAFT_CORS_ORIGINS` | empty | Comma-separated allowed browser origins; empty disables CORS middleware |
| `ARCHDRAFT_HOST` | `127.0.0.1` | API bind host |
| `ARCHDRAFT_PORT` | `8000` | API bind port |
| `ARCHDRAFT_STRICT_GENERATION` | `false` | If true, any sheet failure aborts the request |

## Python API

```python
from archdraft.core.registry import SheetRegistry
from archdraft.schemas import BuildingModel, Opening, Room, Wall

# Build your building model
model = BuildingModel(
    building_type="residential",
    building_name="My House",
    floors=1,
    rooms=[Room(id="R1", name="Living Room", area_m2=28, floor_finish="hardwood")],
    walls=[Wall(id="W1", type="external", material="brick", thickness_mm=240,
                from_=[0, 0], to=[8000, 0])],
    openings=[Opening(id="D1", kind="door", wall_id="W1",
                      width_mm=1000, height_mm=2100, offset_mm=2000, tag="M1021")],
)

# Generate drawings through the registered sheet generators
registry = SheetRegistry.with_defaults()
results = registry.generate_all(model, "./output/job-001", "job-001", strict=True)
print(results)
```

## Standards Implemented

- **AIA CAD Layer Guidelines (NCS v5)**: 36 standard layers
- **GB/T 50001-2017**: Chinese architectural drafting standard (dimension styles, line weights, title blocks)
- **ISO 128**: Technical drawing line types
- **22G101-1**: Chinese structural drawing standard (concrete reinforcement notation)
- **GB 50011**: Seismic design code references

## Architecture

```
src/archdraft/
├── api/                 # FastAPI app and route models
├── cli/                 # Click CLI entry point
├── core/                # Registry, errors, logging, coordinates
├── dxf/                 # Shared DXF writer and drawing helpers
├── rules/pack_v0.yaml   # Standard rule pack (layers, linetypes, materials, text heights)
├── sheets/              # Sheet generators for architectural, structural, schedules, MEP
├── vlm/                 # VLM prompt and OpenAI-compatible client
├── config.py            # Runtime settings and drafting constants
└── schemas.py           # Pydantic data models
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Areas where help is most needed:
- MEP drawings (plumbing, electrical, HVAC)
- More construction detail types
- Additional building code standards
- VLM accuracy improvements
- Test coverage

## Disclaimer

**AI-generated construction documents are NOT suitable for direct construction use.** Every generated sheet includes review checklists and disclaimers. All drawings must be reviewed and stamped by a licensed architect or structural engineer before construction.

## License

MIT — see [LICENSE](LICENSE) for details.
