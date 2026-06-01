# Production Runtime Hardening Design

## Goal

Make ArchDraft-AI safe enough for a first production-style deployment by tightening runtime configuration, API boundaries, generation error handling, Python version alignment, and regression tests.

## Scope

This first pass hardens the existing API and CLI runtime. It does not add authentication, background jobs, persistent storage, object storage, or architectural code-compliance validation. Those are larger platform and domain-quality projects that should follow after the service has a stable production base.

## Current Risks

- The project declares Python `>=3.10`, CI tests `3.10` through `3.12`, but README still advertises Python 3.9+. The current code imports fail on Python 3.9.
- `api/app.py` hard-codes permissive CORS and binds `0.0.0.0:8000` without environment-based settings.
- The generation API writes to an unrestricted temporary directory and returns local filesystem paths.
- User-supplied `job_id` is not normalized or constrained before becoming part of a directory prefix.
- Sheet generation runs as one opaque operation. A sheet failure can abort the whole request without a stable error contract.
- API models expose `png` and `svg` flags, but the endpoint does not implement preview rendering.
- README examples refer to old module paths and installation commands.

## Design

### Settings

Add a small, dependency-free runtime settings model in `archdraft.config`:

- `ARCHDRAFT_OUTPUT_DIR`: base directory for API outputs. Defaults to `<system-temp>/archdraft`.
- `ARCHDRAFT_CORS_ORIGINS`: comma-separated allowed origins. Empty means no CORS middleware.
- `ARCHDRAFT_HOST`: API bind host for `archdraft-api`. Defaults to `127.0.0.1`.
- `ARCHDRAFT_PORT`: API bind port. Defaults to `8000`.
- `ARCHDRAFT_STRICT_GENERATION`: `1/true/yes/on` means sheet failures abort the request. Defaults to non-strict.

Settings are loaded at app startup and may be supplied explicitly in tests.

### API App

Replace the module-level hard-coded app construction with `create_app(settings=None)`. The exported `app` remains for ASGI compatibility. CORS middleware is only installed when allowed origins are configured.

### Generation API

The generation route will:

- Accept only safe job IDs matching `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`.
- Generate a random 12-character job ID when none is supplied.
- Write outputs under `<output_root>/<job_id>`.
- Return relative paths from the output root rather than raw arbitrary temp paths.
- Return HTTP 400 for JSON/model/job ID validation errors.
- Return HTTP 500 with a stable `{"error": ...}` detail for generation failures.

### Sheet Registry

Add `strict` support to `SheetRegistry.generate_all`. In non-strict mode, failed sheets are logged and omitted from successful results. In strict mode, failures raise `GenerationError`. This preserves existing CLI behavior by default while letting production API requests choose strictness through settings.

### Docs And Version Alignment

Update README and metadata to consistently require Python 3.10+. Replace old install/import examples with the current `src/archdraft` package API and `pip install -e ".[dev,api]"`.

## Test Strategy

Add regression tests for:

- Settings parsing defaults and env overrides.
- CORS middleware behavior through `create_app`.
- Safe job ID validation.
- API output root containment.
- Non-strict registry behavior.
- Strict registry failure behavior.

Run:

```bash
PYTHONPATH=src python3.12 -m pytest -q
python3.12 -m ruff check src/ tests/
python3.12 -m mypy src/archdraft/
```

If local Python 3.12 dependencies are missing, install the package in editable mode with `python3.12 -m pip install -e ".[dev,api]"` before verification.
