FROM python:3.13-slim AS runner

ARG UID=1000
ARG GID=1000

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_CACHE_DIR=/home/appuser/.cache/uv \
    FASTEMBED_CACHE_PATH=/home/appuser/.cache/fastembed \
    PATH="/app/.venv/bin:$PATH"

RUN groupadd --gid ${GID} appuser \
    && useradd --uid ${UID} --gid ${GID} --create-home appuser \
    && mkdir -p /app /home/appuser/.cache/uv /home/appuser/.cache/fastembed \
    && chown -R appuser:appuser /app /home/appuser/.cache

WORKDIR /app
USER appuser

# 1. Copy workspace's manifests for better docker caching
COPY --chown=appuser:appuser pyproject.toml uv.lock ./
COPY --chown=appuser:appuser packages/soc-core/pyproject.toml packages/soc-core/pyproject.toml
COPY --chown=appuser:appuser packages/soc-redis/pyproject.toml packages/soc-redis/pyproject.toml
COPY --chown=appuser:appuser services/embedding/pyproject.toml services/embedding/pyproject.toml

# 2. Install third party depedencies (without local projects)
RUN --mount=type=cache,target=/home/appuser/.cache/uv,uid=${UID},gid=${GID} \
    uv sync --frozen --no-dev --no-install-project --no-install-workspace

# 3. Copy original source code and packages source code
COPY --chown=appuser:appuser packages/ packages/
COPY --chown=appuser:appuser services/embedding/ services/embedding/
COPY --chown=appuser:appuser src/ src/

# 4. Install internal packages (soc-core, soc-redis, soc-agent) into .venv
RUN --mount=type=cache,target=/home/appuser/.cache/uv,uid=${UID},gid=${GID} \
    uv sync --frozen --no-dev