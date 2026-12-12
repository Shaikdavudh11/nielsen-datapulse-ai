FROM python:3.13.17-slim-bookworm@sha256:e32be0e55814a08977501ca863271d9bd02443710db8f2afaf8372e2c4508530
RUN pip install --no-cache-dir uv==0.11.15 && useradd --uid 10001 --create-home app
WORKDIR /app
COPY apps/backend/pyproject.toml apps/backend/uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project
COPY apps/backend/src ./src
COPY apps/backend/alembic.ini ./
COPY apps/backend/alembic ./alembic
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-editable
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER 10001:10001
CMD ["uvicorn", "datapulse.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
