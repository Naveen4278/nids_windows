#!/bin/bash

set -e

PURGE_VOLUMES=false
if [ "$1" = "--purge" ] || [ "$1" = "-v" ]; then
    PURGE_VOLUMES=true
fi

echo "======================================================================"
echo " Stopping Enhanced NIDS Container Services"
echo "======================================================================"

if ! command -v docker > /dev/null 2>&1; then
    echo "ERROR: 'docker' CLI not found on host."
    exit 1
fi

if [ "$PURGE_VOLUMES" = true ]; then
    echo "WARNING: Purging all persistent data volumes (PostgreSQL, Storage, Kafka, Spark)..."
    docker compose --profile local --profile distributed down -v --remove-orphans
else
    echo "Stopping containers while preserving persistent data volumes..."
    docker compose --profile local --profile distributed down --remove-orphans
fi

echo "All Enhanced NIDS services have been stopped."
