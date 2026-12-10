import pytest
import uuid

@pytest.mark.asyncio
async def test_dashboard_analytics_reports_and_experiments(async_client):
    exp_res = await async_client.post('/api/v1/experiments', json={'name': 'Exp-PyTorch-1D-CNN', 'description': 'Benchmark run on M2 GPU'})
    assert exp_res.status_code == 201
    exp_data = exp_res.json()
    assert exp_data['name'] == 'Exp-PyTorch-1D-CNN'
    job_payload = {'name': 'Integration-Training-Job', 'architecture': '1D-CNN', 'epochs': 2, 'batch_size': 32, 'learning_rate': 0.001}
    job_res = await async_client.post('/api/v1/training/jobs', json=job_payload)
    assert job_res.status_code == 202
    job_data = job_res.json()
    assert 'job_id' in job_data
    bg_job_id = job_data['job_id']
    status_res = await async_client.get(f'/api/v1/training/jobs/{bg_job_id}')
    assert status_res.status_code == 200
    assert status_res.json()['name'] == job_payload['name']
    stats_res = await async_client.get('/api/v1/dashboard/stats')
    assert stats_res.status_code == 200
    stats = stats_res.json()
    assert 'total_inspected_flows' in stats
    assert 'storage_quota_gb' in stats
    assert stats['storage_quota_gb'] == 20.0
    analytics_res = await async_client.get('/api/v1/analytics/summary')
    assert analytics_res.status_code == 200
    analytics = analytics_res.json()
    assert 'attack_breakdown' in analytics
    assert 'protocol_breakdown' in analytics
    assert 'top_attackers' in analytics
    assert 'hourly_trend' in analytics
    assert isinstance(analytics['top_attackers'], list)
    assert isinstance(analytics['hourly_trend'], list)
    rep_payload = {'title': 'Integration-Compliance-Report', 'category': 'compliance', 'format': 'json', 'parameters': {'scope': 'DMZ-Zone', 'audit_version': 'v1.0'}}
    rep_res = await async_client.post('/api/v1/reports/generate', json=rep_payload)
    assert rep_res.status_code == 201
    report = rep_res.json()
    assert report['title'] == rep_payload['title']
    report_id = report['id']
    down_res = await async_client.get(f'/api/v1/reports/{report_id}/download')
    assert down_res.status_code == 200
    assert 'Integration-Compliance-Report' in down_res.text
    log_payload = {'level': 'INFO', 'component': 'test_suite', 'message': 'Integration test cycle executed successfully.'}
    log_create = await async_client.post('/api/v1/system/logs', json=log_payload)
    assert log_create.status_code == 201
    log_list = await async_client.get('/api/v1/system/logs')
    assert log_list.status_code == 200
    assert len(log_list.json()) >= 1
    settings_get = await async_client.get('/api/v1/system/settings')
    assert settings_get.status_code == 200
    current_settings = settings_get.json()
    assert 'ram_limit_percent' in current_settings
    assert 'database_connected' in current_settings
    assert current_settings['database_connected'] is True
    settings_update = await async_client.post('/api/v1/system/settings', json={'ram_limit_percent': 88.0, 'confidence_threshold': 0.85})
    assert settings_update.status_code == 200
    updated_data = settings_update.json()
    assert updated_data['ram_limit_percent'] == 88.0
    assert updated_data['confidence_threshold'] == 0.85
