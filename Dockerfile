# syntax=docker/dockerfile:1
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PYTHONPYCACHEPREFIX=/app/cache/pycache \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg fontconfig fonts-noto-core fonts-noto-cjk \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml uv.lock LICENSE ./
COPY integrations/media-publisher/src/publishing_backend/pyproject.toml integrations/media-publisher/src/publishing_backend/pyproject.toml
COPY integrations/media-publisher/src/publishing_backend/ integrations/media-publisher/src/publishing_backend/
COPY integrations/media-analysis/pyproject.toml integrations/media-analysis/uv.lock integrations/media-analysis/README.md integrations/media-analysis/LICENSE integrations/media-analysis/
COPY integrations/media-analysis/src/ integrations/media-analysis/src/
COPY tools/ tools/
COPY mcp/ mcp/
COPY workflows/ workflows/
COPY .github/scripts/ .github/scripts/
COPY .agents/skills/ .agents/skills/
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable --no-dev --reinstall-package media-factory --extra mcp --extra publishing
ENV MEDIA_ANALYSIS_WORKSPACE=/app/integrations/media-analysis \
    MEDIA_PUBLISHER_DIR=/app/integrations/media-publisher \
    PYTHONSAFEPATH=1
WORKDIR /app
VOLUME ["/app/integrations/media-analysis/data", "/app/integrations/media-analysis/cache", "/app/cache"]
CMD ["python"]
