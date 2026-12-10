#!/bin/bash
set -e

echo "=== Starting Enhanced NIDS Backend Container ==="

if [ -n "$DATABASE_URL" ] || [ -n "$DATABASE_SYNC_URL" ]; then
    echo "Checking database connectivity..."
    python3 - << 'EOF'
import os
import sys
import time
from urllib.parse import urlparse

db_url = os.getenv("DATABASE_SYNC_URL") or os.getenv("DATABASE_URL", "")
db_url = db_url.replace("+asyncpg", "").replace("+psycopg2", "")

if db_url and "localhost" not in db_url and "127.0.0.1" not in db_url:
    print(f"Connecting to database host: {urlparse(db_url).hostname}...")
    max_retries = 30
    import psycopg2
    for attempt in range(1, max_retries + 1):
        try:
            conn = psycopg2.connect(db_url)
            conn.close()
            print("Database connection verified successfully.")
            sys.exit(0)
        except Exception as e:
            if attempt == max_retries:
                print(f"Warning: Database check timed out ({e}). Proceeding anyway.")
                sys.exit(0)
            print(f"Waiting for database... ({attempt}/{max_retries})")
            time.sleep(1)
EOF
fi

STORAGE_DIR="${STORAGE_ROOT:-/app/data}"
echo "Ensuring storage layout in ${STORAGE_DIR}..."
mkdir -p "${STORAGE_DIR}/raw" \
         "${STORAGE_DIR}/processed" \
         "${STORAGE_DIR}/models" \
         "${STORAGE_DIR}/checkpoints" \
         "${STORAGE_DIR}/reports" \
         "${STORAGE_DIR}/logs" \
         "${STORAGE_DIR}/hdfs/raw" \
         "${STORAGE_DIR}/hdfs/processed" \
         "${STORAGE_DIR}/hdfs/archive"

if [ "${RUN_MIGRATIONS:-true}" = "true" ] && [ -n "$DATABASE_URL" ]; then
    echo "Running database migrations (Alembic upgrade head)..."
    alembic upgrade head || echo "Warning: Alembic migration completed with warnings or DB is up-to-date."
fi

echo "=== Backend Initialization Complete. Starting Service ==="
exec "$@"
