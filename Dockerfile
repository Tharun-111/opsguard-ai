# The deployed demo has no raw dataset, fitted model, notebook or training stack.
FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/index.html frontend/vite.config.js ./
COPY frontend/src ./src
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/src PORT=8000
WORKDIR /app
COPY requirements-runtime.txt ./
RUN python -m pip install --no-cache-dir -r requirements-runtime.txt \
 && groupadd --gid 10001 opsguard && useradd --no-create-home --uid 10001 --gid 10001 opsguard
COPY src/opsguard ./src/opsguard
COPY artifacts/demo_events.json artifacts/sample_evaluation.json ./artifacts/
COPY --from=frontend /build/dist ./frontend/dist
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/health', timeout=2).close()"
# Must be a single worker: demo sessions are process-local, not shared storage.
CMD ["sh", "-c", "exec python -m uvicorn opsguard.api:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --no-access-log"]
