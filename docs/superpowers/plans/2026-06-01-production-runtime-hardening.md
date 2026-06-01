# Production Runtime Hardening Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Harden ArchDraft-AI's first production runtime boundary without changing drawing algorithms.

**Architecture:** Add a dependency-free settings layer, construct FastAPI through `create_app`, constrain API output/job IDs, and add registry failure isolation. Keep the current CLI/API surface compatible while making runtime behavior configurable and testable.

**Tech Stack:** Python 3.10+, FastAPI, Pydantic v2, Click, pytest, ruff, mypy, ezdxf.

---

### Task 1: Settings Layer

**Files:**
- Modify: `src/archdraft/config.py`
- Create: `tests/test_core/test_config.py`

- [ ] Write tests for defaults, comma-separated CORS parsing, output directory expansion, and strict generation boolean parsing.
- [ ] Implement `ArchDraftSettings`, `get_settings()`, and `parse_bool()`.
- [ ] Run `PYTHONPATH=src python3.12 -m pytest tests/test_core/test_config.py -q`.

### Task 2: API App Configuration

**Files:**
- Modify: `src/archdraft/api/app.py`
- Create: `tests/test_api/test_app.py`

- [ ] Write tests proving CORS is absent when no origins are configured and present for configured origins.
- [ ] Implement `create_app(settings=None)` and keep exported `app`.
- [ ] Make `run()` use `ARCHDRAFT_HOST` and `ARCHDRAFT_PORT`.
- [ ] Run `PYTHONPATH=src python3.12 -m pytest tests/test_api/test_app.py -q`.

### Task 3: Generation API Boundary

**Files:**
- Modify: `src/archdraft/api/models.py`
- Modify: `src/archdraft/api/routes/generation.py`
- Modify: `tests/test_api/test_generation.py`

- [ ] Write tests for invalid job IDs, configured output root, relative result paths, and strict generation error response.
- [ ] Implement safe job ID validation and output directory creation under settings output root.
- [ ] Return HTTP 400 for invalid JSON/model/job ID and HTTP 500 for generation failures.
- [ ] Run `PYTHONPATH=src python3.12 -m pytest tests/test_api/test_generation.py -q`.

### Task 4: Registry Failure Isolation

**Files:**
- Modify: `src/archdraft/core/registry.py`
- Modify: `tests/test_core/test_registry.py`

- [ ] Write tests for non-strict omission of failed sheets and strict `GenerationError`.
- [ ] Implement `generate_all(..., strict=False)` with logging and error wrapping.
- [ ] Run `PYTHONPATH=src python3.12 -m pytest tests/test_core/test_registry.py -q`.

### Task 5: Version And Documentation Alignment

**Files:**
- Modify: `README.md`
- Modify: `pyproject.toml`

- [ ] Update README Python badge and install commands to Python 3.10+ and current package paths.
- [ ] Keep `requires-python = ">=3.10"` and CI matrix aligned.
- [ ] Run `python3.12 -m pip install -e ".[dev,api]"` if local verification dependencies are missing.

### Task 6: Full Verification

**Files:**
- No new files.

- [ ] Run `PYTHONPATH=src python3.12 -m pytest -q`.
- [ ] Run `python3.12 -m ruff check src/ tests/`.
- [ ] Run `python3.12 -m mypy src/archdraft/`.
- [ ] Run `git diff --stat` and review only intended files changed.
