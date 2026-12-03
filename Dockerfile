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
COPY tools/ tools/
COPY agent/ agent/
COPY mcp/ mcp/
COPY workflows/ workflows/
COPY ops/anime/ ops/anime/
COPY .github/scripts/ .github/scripts/
COPY .agents/skills/ .agents/skills/
ARG INSTALL_AGENT=false
RUN --mount=type=cache,target=/root/.cache/uv \
    if [ "$INSTALL_AGENT" = "true" ]; then \
        uv sync --locked --no-editable --no-dev --reinstall-package media-factory --extra agent; \
    else \
        uv sync --locked --no-editable --no-dev --reinstall-package media-factory --extra mcp --extra publishing; \
    fi
ENV MEDIA_FACTORY_WORKSPACE=/app \
    MEDIA_PUBLISHER_DIR=/app/integrations/media-publisher \
    PYTHONSAFEPATH=1
WORKDIR /app
VOLUME ["/app/data", "/app/cache"]
CMD ["python"]
