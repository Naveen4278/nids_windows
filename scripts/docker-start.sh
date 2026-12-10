#!/bin/bash

set -e

PROFILE="${1:-local}"

echo "======================================================================"
echo " Starting Enhanced NIDS in [${PROFILE}] mode"
echo "======================================================================"

if ! command -v docker > /dev/null 2>&1; then
    echo "ERROR: 'docker' CLI not found on host. Please install Docker Desktop or container engine."
    exit 1
fi

if [ ! -f .env.docker ] && [ -f .env.docker.example ]; then
    echo "Creating .env.docker from template..."
    cp .env.docker.example .env.docker
fi

case "$PROFILE" in
    local)
        echo "Launching Local Profile (PostgreSQL + Backend + Frontend)..."
        docker compose --profile local up -d --build
        ;;
    distributed)
        echo "Launching Distributed Profile (PostgreSQL + Kafka + Spark + Backend + Frontend)..."
        docker compose --profile distributed up -d --build
        ;;
    *)
        echo "Unknown profile: ${PROFILE}. Use 'local' or 'distributed'."
        exit 1
        ;;
esac

echo ""
echo "Waiting for services to become healthy..."
sleep 5
docker compose ps

echo ""
echo "======================================================================"
echo " Enhanced NIDS is starting up:"
echo "   - Frontend Dashboard: http://localhost:3000"
echo "   - Backend API Docs:   http://localhost:8080/docs"
echo "   - Health Endpoint:    http://localhost:8080/api/health"
if [ "$PROFILE" = "distributed" ]; then
    echo "   - Spark Master Web UI: http://localhost:8081"
    echo "   - Kafka Broker:        localhost:9092"
fi
echo "======================================================================"
