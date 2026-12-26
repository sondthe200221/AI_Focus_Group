FROM node:22-alpine AS frontend-build
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
COPY locales/ /locales/
ENV VITE_DEMO_MODE=true
ARG VITE_DEMO_SOURCE_URL=""
ENV VITE_DEMO_SOURCE_URL=$VITE_DEMO_SOURCE_URL
RUN npm run build

FROM python:3.11 AS demo
COPY --from=ghcr.io/astral-sh/uv:0.9.26 /uv /uvx /bin/
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/ ./
RUN uv sync --frozen --no-dev
COPY locales/ /app/locales/
COPY --from=frontend-build /web/dist /app/frontend/dist
RUN mkdir -p /app/backend/uploads /app/backend/logs \
    && chown -R 10001:10001 /app/backend/uploads /app/backend/logs
ENV PATH="/app/backend/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEMO_MODE=1 \
    FLASK_DEBUG=False
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)" || exit 1
CMD ["uvicorn", "demo_server:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
