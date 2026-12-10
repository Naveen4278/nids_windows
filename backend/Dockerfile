
FROM python:3.11-slim AS runtime

LABEL maintainer="Enhanced NIDS Engineering Team" \
      description="Enhanced Network Intrusion Detection System - FastAPI Backend Engine" \
      version="1.0.0"

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080 \
    HOST=0.0.0.0 \
    STORAGE_ROOT=/app/data \
    PYTHONPATH=/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    g++ \
    libpq-dev \
    procps \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd -g 10001 nidsgroup && \
    useradd -u 10001 -g nidsgroup -s /bin/bash -m nidsuser

WORKDIR /app

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend/alembic.ini /app/alembic.ini
COPY backend /app/backend
RUN chmod +x /app/backend/docker-entrypoint.sh

RUN mkdir -p /app/data/raw \
             /app/data/processed \
             /app/data/models \
             /app/data/checkpoints \
             /app/data/reports \
             /app/data/logs \
             /app/data/hdfs/raw \
             /app/data/hdfs/processed \
             /app/data/hdfs/archive && \
    chown -R nidsuser:nidsgroup /app

USER nidsuser

HEALTHCHECK --interval=20s --timeout=5s --start-period=15s --retries=3 \
    CMD curl --fail http://localhost:8080/api/health || exit 1

EXPOSE 8080

ENTRYPOINT ["/app/backend/docker-entrypoint.sh"]
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8080"]
