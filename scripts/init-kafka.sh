#!/bin/bash

set -e

BOOTSTRAP_SERVER="${KAFKA_BOOTSTRAP_SERVER:-kafka:9092}"
echo "Waiting for Apache Kafka at ${BOOTSTRAP_SERVER}..."

until /opt/kafka/bin/kafka-topics.sh --bootstrap-server "${BOOTSTRAP_SERVER}" --list > /dev/null 2>&1; do
    echo "Kafka not ready yet... sleeping 2s"
    sleep 2
done

echo "Apache Kafka is ready. Provisioning NIDS streaming topics..."

TOPICS=(
    "nids.events.raw:3:1"
    "nids.events.processed:3:1"
    "nids.alerts:3:1"
    "nids.events.dlq:3:1"
)

for topic_def in "${TOPICS[@]}"; do
    IFS=":" read -r name partitions replication <<< "$topic_def"
    echo "Creating topic: ${name} (partitions: ${partitions}, replication: ${replication})..."
    /opt/kafka/bin/kafka-topics.sh --bootstrap-server "${BOOTSTRAP_SERVER}" \
        --create --if-not-exists \
        --topic "${name}" \
        --partitions "${partitions}" \
        --replication-factor "${replication}"
done

echo "Listing active Kafka topics:"
/opt/kafka/bin/kafka-topics.sh --bootstrap-server "${BOOTSTRAP_SERVER}" --list

echo "Kafka provisioning completed successfully."
