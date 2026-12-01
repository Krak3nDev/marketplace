# syntax=docker/dockerfile:1.7

FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_NO_DEV=1

WORKDIR /app

# Install uv binary (pinned)
COPY --from=ghcr.io/astral-sh/uv:0.9.17 /uv /uvx /bin/

# Prime deps layer from lockfiles (the workspace member's pyproject.toml too: the lock names it)
COPY pyproject.toml uv.lock ./
COPY packages/password-hashing/pyproject.toml packages/password-hashing/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-workspace --no-editable

# Add source and install the project and packages/password-hashing (non-editable, byte-compiled; migrations and
# logging.json are package data)
COPY . .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable

FROM python:3.12-slim

# The deployed commit, shown by GET /version. Render passes its build environment as build args
# (RENDER_GIT_COMMIT, also set at runtime); elsewhere: docker build --build-arg GIT_SHA=$(git rev-parse HEAD)
ARG GIT_SHA=""
ARG RENDER_GIT_COMMIT=""

ENV PATH="/app/.venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    GIT_SHA=${GIT_SHA:-${RENDER_GIT_COMMIT}} \
    PORT=8000

WORKDIR /app

# Non-root runtime
RUN useradd --create-home app
USER app

# Bring in the prebuilt environment only (psycopg[binary] bundles libpq)
COPY --from=builder --chown=app:app /app/.venv /app/.venv

ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000

# Structural migrations (alembic upgrade head), then the API on $PORT — the same start on staging and prod.
# Data updates, online indexes and seed are separate commands: marketplace update-data | create-indexes | seed
CMD ["marketplace", "start"]
