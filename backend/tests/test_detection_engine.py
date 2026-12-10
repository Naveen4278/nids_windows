import os
import io
import uuid
import pytest
from httpx import AsyncClient
from backend.app.ml.streaming_engine import StreamingIntrusionEngine

@pytest.mark.asyncio
async def test_single_flow_prediction_normal(async_client: AsyncClient):
    payload = {'source_ip': '192.168.1.105', 'destination_ip': '10.0.0.1', 'source_port': 51234, 'destination_port': 443, 'protocol': 'TCP', 'packet_length': 1420, 'flow_duration': 0.45}
    res = await async_client.post('/api/v1/detection/predict', json=payload)
    assert res.status_code == 200
    data = res.json()
    assert 'prediction_id' in data
    assert 'timestamp' in data
    assert data['source_ip'] == '192.168.1.105'
    assert data['destination_ip'] == '10.0.0.1'
    assert data['protocol'] == 'TCP'
    assert data['confidence'] > 0.0
    assert data['inference_latency_ms'] >= 0.0
    assert 'model_name' in data
    assert 'version_string' in data

@pytest.mark.asyncio
async def test_single_flow_prediction_attack_and_alert(async_client: AsyncClient):
    payload = {'source_ip': '203.0.113.88', 'destination_ip': '10.0.0.1', 'source_port': 49152, 'destination_port': 22, 'protocol': 'TCP', 'packet_length': 128, 'flow_duration': 0.05}
    res = await async_client.post('/api/v1/detection/predict', json=payload)
    assert res.status_code == 200
    data = res.json()
    assert 'prediction_id' in data
    assert 'detection_event_id' in data

@pytest.mark.asyncio
async def test_batch_csv_prediction(async_client: AsyncClient):
    csv_content = 'source_ip,destination_ip,source_port,destination_port,protocol,packet_length,flow_duration\n192.168.1.10,10.0.0.1,50001,80,TCP,450,1.2\n192.168.1.11,10.0.0.1,50002,443,TCP,1200,0.8\n203.0.113.5,10.0.0.1,50003,22,TCP,128,0.05\n198.51.100.2,10.0.0.1,50004,80,TCP,54,45.0\n192.168.1.15,10.0.0.1,50005,53,UDP,320,0.02\n'
    files = {'file': ('test_flow_batch.csv', io.BytesIO(csv_content.encode('utf-8')), 'text/csv')}
    res = await async_client.post('/api/v1/detection/batch/csv', files=files)
    assert res.status_code == 200
    data = res.json()
    assert data['total_samples'] == 5
    assert data['normal_samples'] + data['attack_samples'] == 5
    assert 'batch_id' in data
    assert 'average_inference_latency_ms' in data

@pytest.mark.asyncio
async def test_streaming_queue_and_status(async_client: AsyncClient):
    flows = [{'source_ip': '192.168.1.55', 'destination_ip': '10.0.0.1', 'source_port': 45000, 'destination_port': 80, 'protocol': 'TCP', 'packet_length': 512, 'flow_duration': 1.0}, {'source_ip': '192.168.1.56', 'destination_ip': '10.0.0.1', 'source_port': 45001, 'destination_port': 443, 'protocol': 'TCP', 'packet_length': 1024, 'flow_duration': 0.5}]
    res_push = await async_client.post('/api/v1/detection/stream/push', json={'flows': flows})
    assert res_push.status_code == 200
    push_data = res_push.json()
    assert push_data['status'] == 'queued'
    assert push_data['enqueued_count'] == 2
    res_stat = await async_client.get('/api/v1/detection/stream/status')
    assert res_stat.status_code == 200
    status_data = res_stat.json()
    assert 'queue_depth' in status_data
    assert 'total_enqueued' in status_data
    assert 'throughput_flows_per_sec' in status_data
    assert 'simulator' in status_data

@pytest.mark.asyncio
async def test_demonstration_traffic_simulator(async_client: AsyncClient):
    res_start = await async_client.post('/api/v1/detection/simulator/start', json={'rate_per_second': 10, 'attack_ratio': 0.3, 'mode': 'mixed'})
    assert res_start.status_code == 200
    start_data = res_start.json()
    assert start_data['is_running'] is True
    assert start_data['rate_per_second'] == 10
    assert 'Demonstration' in start_data['label']
    assert 'Does not block connections' in start_data['safety_notice']
    res_stat = await async_client.get('/api/v1/detection/simulator/status')
    assert res_stat.status_code == 200
    assert res_stat.json()['is_running'] is True
    res_stop = await async_client.post('/api/v1/detection/simulator/stop')
    assert res_stop.status_code == 200
    assert res_stop.json()['is_running'] is False

@pytest.mark.asyncio
async def test_prediction_history_endpoint(async_client: AsyncClient):
    res = await async_client.get('/api/v1/detection/history?page=1&page_size=10')
    assert res.status_code == 200
    data = res.json()
    assert 'page' in data
    assert 'page_size' in data
    assert 'total' in data
    assert 'items' in data
    assert isinstance(data['items'], list)
    if len(data['items']) > 0:
        first = data['items'][0]
        assert 'predicted_label' in first
        assert 'confidence' in first
        assert 'source_ip' in first

@pytest.mark.asyncio
async def test_prediction_export_csv_and_json(async_client: AsyncClient):
    res_csv = await async_client.get('/api/v1/detection/export?format=csv&limit=5')
    assert res_csv.status_code == 200
    assert 'text/csv' in res_csv.headers['content-type']
    assert 'Event ID' in res_csv.text
    res_json = await async_client.get('/api/v1/detection/export?format=json&limit=5')
    assert res_json.status_code == 200
    assert 'application/json' in res_json.headers['content-type']
    json_data = res_json.json()
    assert isinstance(json_data, list)
