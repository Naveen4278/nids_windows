import io
import time
import uuid
import pytest
import pandas as pd
from backend.app.bigdata.config import bigdata_config
from backend.app.bigdata.kafka_engine import KafkaFlowMessage, NIDSKafkaProducer, kafka_producer
from backend.app.bigdata.spark_engine import SparkSchemaDefinition, SparkFeatureTransformer, spark_streaming_engine
from backend.app.bigdata.hdfs_storage import HDFSDataLakeManager, hdfs_lake_manager
from backend.app.bigdata.facade import big_data_facade

def test_kafka_message_validation_and_dlq():
    valid_data = {'source_ip': '192.168.1.100', 'destination_ip': '10.0.0.1', 'source_port': 45120, 'destination_port': 443, 'protocol': 'TCP', 'packet_length': 1500, 'flow_duration': 0.45}
    msg = KafkaFlowMessage(**valid_data)
    assert msg.source_ip == '192.168.1.100'
    assert msg.destination_port == 443
    assert msg.protocol == 'TCP'
    with pytest.raises(Exception):
        KafkaFlowMessage(source_ip='192.168.1.100', destination_ip='10.0.0.1', source_port=70000, destination_port=80, protocol='TCP')
    msg_other = KafkaFlowMessage(source_ip='192.168.1.100', destination_ip='10.0.0.1', source_port=1234, destination_port=53, protocol='UNKNOWN_CUSTOM_PROTO')
    assert msg_other.protocol == 'OTHER'

@pytest.mark.asyncio
async def test_kafka_producer_publishing_and_dlq_buffering():
    producer = NIDSKafkaProducer()
    await producer.start()
    flow = {'source_ip': '192.168.1.55', 'destination_ip': '172.16.0.4', 'source_port': 50000, 'destination_port': 80, 'protocol': 'TCP', 'packet_length': 1024, 'flow_duration': 1.2}
    success, result = await producer.publish_flow(flow, topic='nids.events.raw')
    assert success is True
    assert result['source_ip'] == '192.168.1.55'
    bad_flow = {'source_ip': '192.168.1.55', 'destination_ip': '172.16.0.4', 'source_port': 99999, 'destination_port': 80, 'protocol': 'TCP'}
    b_success, b_result = await producer.publish_flow(bad_flow)
    assert b_success is False
    assert producer.total_dlq >= 1
    assert len(producer.get_dlq_messages()) >= 1
    stats = producer.get_stats()
    assert stats['total_published'] >= 1
    assert stats['total_dlq'] >= 1

def test_spark_schema_and_feature_transformation():
    schema = SparkSchemaDefinition.get_flow_schema_json()
    assert schema['type'] == 'struct'
    field_names = [f['name'] for f in schema['fields']]
    assert 'source_ip' in field_names
    assert 'packet_length' in field_names
    assert 'flow_duration' in field_names
    transformer = SparkFeatureTransformer()
    sample_flows = [{'source_ip': '10.0.0.50', 'destination_ip': '192.168.1.1', 'source_port': 40001, 'destination_port': 80, 'protocol': 'TCP', 'packet_length': 1400, 'flow_duration': 0.5, 'sbytes': 1000, 'dbytes': 400}, {'source_ip': '10.0.0.50', 'destination_ip': '192.168.1.1', 'source_port': 40002, 'destination_port': 80, 'protocol': 'TCP', 'packet_length': 600, 'flow_duration': 0.2, 'sbytes': 400, 'dbytes': 200}]
    df, meta = transformer.transform_micro_batch(sample_flows)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 2
    assert 'protocol_idx' in df.columns
    assert 'bytes_per_sec' in df.columns
    assert 'syn_ack_ratio' in df.columns
    assert 'rolling_flow_count_5min' in df.columns
    assert df.loc[1, 'rolling_flow_count_5min'] == 2.0
    assert meta['execution_mode'] == 'local_arm64'

@pytest.mark.asyncio
async def test_spark_streaming_micro_batch_inference():
    flows = [{'source_ip': '192.168.1.10', 'destination_ip': '10.0.0.2', 'source_port': 50000, 'destination_port': 22, 'protocol': 'TCP', 'packet_length': 2048, 'flow_duration': 0.05}, {'source_ip': '192.168.1.11', 'destination_ip': '10.0.0.2', 'source_port': 50001, 'destination_port': 80, 'protocol': 'TCP', 'packet_length': 512, 'flow_duration': 1.0}]
    batch_res = await spark_streaming_engine.process_streaming_micro_batch(flows)
    assert batch_res['status'] == 'success'
    assert batch_res['micro_batch_count'] == 2
    assert 'inference_latency_ms' in batch_res
    stats = spark_streaming_engine.get_stats()
    assert stats['execution_mode'] == 'local_arm64'
    assert stats['total_inferred'] >= 2

def test_hdfs_data_lake_tiering(tmp_path):
    lake = HDFSDataLakeManager(root_dir=tmp_path / 'test_hdfs')
    raw_events = [{'event_id': 'e1', 'src_ip': '1.1.1.1', 'dst_ip': '2.2.2.2', 'val': 42}, {'event_id': 'e2', 'src_ip': '1.1.1.1', 'dst_ip': '2.2.2.2', 'val': 43}]
    raw_path = lake.write_raw_events(raw_events)
    assert raw_path.endswith('.jsonl.gz')
    assert lake.raw_dir.exists()
    df = pd.DataFrame([{'event_id': 'e1', 'is_attack': False, 'score': 0.02, 'protocol': 'TCP'}, {'event_id': 'e2', 'is_attack': True, 'score': 0.98, 'protocol': 'UDP'}])
    proc_path = lake.write_processed_events(df)
    assert proc_path.endswith('.parquet')
    read_df = lake.read_processed_events(limit=10)
    assert len(read_df) >= 2
    assert 'is_attack' in read_df.columns
    arch_res = lake.compact_to_archive()
    assert arch_res['status'] == 'success'
    assert arch_res['files_archived_count'] >= 1
    assert arch_res['sha256'] is not None
    assert len(arch_res['sha256']) == 64
    stats = lake.get_lake_stats()
    assert stats['execution_mode'] == 'local_arm64'
    assert 'tiers' in stats
    assert stats['tiers']['raw']['file_count'] >= 1
    assert stats['tiers']['processed']['file_count'] >= 1
    assert stats['tiers']['archive']['file_count'] >= 1

@pytest.mark.asyncio
async def test_bigdata_api_endpoints_end_to_end(async_client):
    res_status = await async_client.get('/api/v1/bigdata/status')
    assert res_status.status_code == 200
    st_data = res_status.json()
    assert st_data['big_data_mode'] == 'ARM64-Local-Integrated'
    assert st_data['distributed_mode'] is False
    assert 'kafka' in st_data
    assert 'spark' in st_data
    assert 'hdfs' in st_data
    assert 'local_queue' in st_data
    flow_payload = {'flow': {'source_ip': '10.0.10.5', 'destination_ip': '192.168.1.1', 'source_port': 44321, 'destination_port': 80, 'protocol': 'TCP', 'packet_length': 1500, 'flow_duration': 0.5}}
    pub_res = await async_client.post('/api/v1/bigdata/kafka/publish', json=flow_payload)
    assert pub_res.status_code == 200
    assert pub_res.json()['status'] == 'published'
    msg_res = await async_client.get('/api/v1/bigdata/kafka/messages')
    assert msg_res.status_code == 200
    assert len(msg_res.json()['messages']) >= 1
    schema_res = await async_client.get('/api/v1/bigdata/spark/schema')
    assert schema_res.status_code == 200
    assert schema_res.json()['type'] == 'struct'
    spark_payload = {'flows': [{'source_ip': '10.0.10.5', 'destination_ip': '192.168.1.1', 'source_port': 44321, 'destination_port': 80, 'protocol': 'TCP', 'packet_length': 1500, 'flow_duration': 0.5}], 'persist_hdfs': True}
    transform_res = await async_client.post('/api/v1/bigdata/spark/transform', json=spark_payload)
    assert transform_res.status_code == 200
    trans_data = transform_res.json()
    assert trans_data['status'] == 'success'
    assert trans_data['micro_batch_count'] == 1
    hdfs_stats = await async_client.get('/api/v1/bigdata/hdfs/stats')
    assert hdfs_stats.status_code == 200
    assert 'tiers' in hdfs_stats.json()
    proc_res = await async_client.get('/api/v1/bigdata/hdfs/processed')
    assert proc_res.status_code == 200
    assert 'records' in proc_res.json()
    arch_res = await async_client.post('/api/v1/bigdata/hdfs/archive', json={'retention_days': 30})
    assert arch_res.status_code == 200
    assert arch_res.json()['status'] in {'success', 'no_files_to_archive'}
