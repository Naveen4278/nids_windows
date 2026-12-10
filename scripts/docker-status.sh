#!/bin/bash

set -e

echo "=== Container Status ==="
docker compose ps || echo "Docker compose not active."

echo ""
echo "=== Endpoint Health Checks ==="
echo -n "Backend API Health (/api/health): "
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8080/api/health 2>/dev/null || echo "UNREACHABLE"

echo -n "Frontend Dashboard (http://localhost:3000): "
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:3000/ 2>/dev/null || echo "UNREACHABLE"

echo -n "Big Data Status (/api/v1/bigdata/status): "
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8080/api/v1/bigdata/status 2>/dev/null || echo "UNREACHABLE"
