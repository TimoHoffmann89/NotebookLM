FROM node:22-alpine AS frontend
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" \
    STATIC_DIR=/app/static \
    PYTHONUNBUFFERED=1

COPY backend/pyproject.toml backend/uv.lock* ./
RUN uv sync --no-dev
COPY backend/ ./
COPY --from=frontend /frontend/dist /app/static

RUN useradd --system --create-home --home-dir /home/app app && \
    mkdir -p /data/uploads /data/models && chown -R app:app /data
USER app
EXPOSE 8000
CMD ["sh", "-c", "python -m alembic upgrade head && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"]
