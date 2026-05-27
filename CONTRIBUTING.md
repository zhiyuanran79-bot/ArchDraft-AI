# Contributing to ArchDraft-AI

Thanks for your interest in contributing. ArchDraft-AI is an open-source tool for AI-assisted architectural CAD drafting.

## Ways to Contribute

- **Rule packs**: contribute drafting rule packs for other standards (ISO 128, AIA, JIS, etc.)
- **Building model schemas**: extend the canonical schema with new element types
- **DXF writer improvements**: add support for sections, elevations, detail callouts
- **VLM prompt tuning**: improve the floor plan extraction prompt
- **Examples**: share interesting building model JSON files
- **Bug reports**: open an issue if something doesn't work

## Development Setup

```bash
git clone https://github.com/YOUR_USERNAME/archdraft-ai.git
cd archdraft-ai
python -m venv .venv
source .venv/bin/activate
pip install -r archdraft/requirements.txt
```

## Adding a New Rule Pack

1. Create a new YAML file in `archdraft/rules/` (e.g., `pack_iso128.yaml`)
2. Follow the schema defined in `pack_v0.yaml`
3. Test: `python -c "from archdraft.rules_engine import RuleEngine; e = RuleEngine('archdraft/rules/pack_iso128.yaml'); print(e.rules['meta'])"`

## Adding a New Example

1. Create a JSON file in `examples/` following the BuildingModel schema
2. Test generation: `python -m archdraft.generate --json examples/your_example.json --output /tmp/test`

## Pull Request Process

1. Fork the repo and create a feature branch
2. Make your changes and test locally
3. Update documentation if needed
4. Open a PR with a clear description of the change

## Code Style

- Python code follows PEP 8
- Use type hints on public functions
- Keep the pydantic schemas as the single source of truth for the data model

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
