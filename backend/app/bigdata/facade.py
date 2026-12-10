from typing import Any, Dict, List, Optional
from backend.app.bigdata.config import bigdata_config
from backend.app.bigdata.kafka_engine import kafka_producer
from backend.app.bigdata.spark_engine import spark_streaming_engine
from backend.app.bigdata.hdfs_storage import hdfs_lake_manager
from backend.app.ml.streaming_engine import StreamingIntrusionEngine
from backend.app.logging_config import logger

class BigDataFacade:

    def __init__(self):
        self.config = bigdata_config
        self.kafka = kafka_producer
        self.spark = spark_streaming_engine
        self.hdfs = hdfs_lake_manager
        self.local_queue = StreamingIntrusionEngine.get_instance()

    async def ingest_flow(self, flow: Dict[str, Any], enqueue_local: bool=True, forward_kafka: bool=True, write_raw_hdfs: bool=True) -> Dict[str, Any]:
        results: Dict[str, Any] = {'event_id': flow.get('event_id')}
        if enqueue_local:
            local_success = await self.local_queue.enqueue_flow(flow)
            results['local_enqueued'] = local_success
        if forward_kafka:
            k_success, k_payload = await self.kafka.publish_flow(flow)
            results['kafka_published'] = k_success
            if not k_success:
                results['kafka_error'] = k_payload.get('error')
        if write_raw_hdfs:
            try:
                hdfs_path = self.hdfs.write_raw_events([flow])
                results['hdfs_raw_path'] = hdfs_path
            except Exception as e:
                logger.warning(f'Failed to write to HDFS raw tier: {e}')
                results['hdfs_raw_error'] = str(e)
        return results

    async def process_spark_batch(self, flows: List[Dict[str, Any]], persist_hdfs: bool=True) -> Dict[str, Any]:
        spark_result = await self.spark.process_streaming_micro_batch(flows)
        if persist_hdfs and spark_result.get('status') == 'success':
            results_list = spark_result.get('results', [])
            if results_list:
                import pandas as pd
                df = pd.DataFrame(results_list)
                parquet_path = self.hdfs.write_processed_events(df)
                spark_result['hdfs_processed_path'] = parquet_path
        return spark_result

    def get_composite_status(self) -> Dict[str, Any]:
        local_status = self.local_queue.get_queue_telemetry()
        kafka_stats = self.kafka.get_stats()
        spark_stats = self.spark.get_stats()
        hdfs_stats = self.hdfs.get_lake_stats()
        return {'big_data_mode': 'ARM64-Local-Integrated', 'distributed_mode': False, 'execution_note': 'ARM64 single-node accelerated local mode (Kafka + Spark engine + HDFS lake)', 'streaming_backend': self.config.STREAMING_BACKEND, 'streaming_processor': self.config.STREAMING_PROCESSOR, 'local_queue': {'depth': local_status['queue_depth'], 'total_enqueued': local_status['total_enqueued'], 'total_processed': local_status['total_processed'], 'throughput_fps': local_status['throughput_flows_per_sec'], 'active_subscribers': local_status['active_subscribers_count']}, 'kafka': kafka_stats, 'spark': spark_stats, 'hdfs': hdfs_stats}
big_data_facade = BigDataFacade()
