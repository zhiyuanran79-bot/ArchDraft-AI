# ── Multi-stage Dockerfile for ArchDraft-AI ─────────────────────────────────
# Build:   docker build --target cli -t archdraft:latest .
# Run:     docker run --rm -v $PWD/output:/output archdraft generate --type residential -o /output
# API:     docker build --target api -t archdraft-api:latest .
# Run API: docker run --rm -p 8000:8000 -v $PWD/output:/output archdraft-api

# ── Base stage ──────────────────────────────────────────────────────────────
FROM python:3.12-slim AS base

WORKDIR /app

# Install system deps (ezdxf needs libc, matplotlib needs freetype)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libfreetype6 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src/ ./src/

# ── CLI stage ───────────────────────────────────────────────────────────────
FROM base AS cli

RUN pip install --no-cache-dir .

ENTRYPOINT ["archdraft"]
CMD ["--help"]

# ── API stage ───────────────────────────────────────────────────────────────
FROM base AS api

RUN pip install --no-cache-dir ".[api]"

ENV ARCHDRAFT_HOST=0.0.0.0 \
    ARCHDRAFT_OUTPUT_DIR=/output

RUN mkdir -p /output

EXPOSE 8000

ENTRYPOINT ["archdraft-api"]
