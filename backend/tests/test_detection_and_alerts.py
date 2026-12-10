import pytest

@pytest.mark.asyncio
async def test_detection_classification_and_alerts(async_client):
    models_res = await async_client.get('/api/v1/models')
    if models_res.status_code == 200:
        for m in models_res.json():
            if m.get('name') == 'DecisionTree-FlowGuard' and m.get('versions'):
                v_id = m['versions'][0]['id']
                await async_client.post(f"/api/v1/models/{m['id']}/versions/{v_id}/activate")
                break
    benign_flow = {'source_ip': '192.168.1.50', 'destination_ip': '10.0.0.1', 'destination_port': 443, 'protocol': 'TCP', 'packet_length': 800, 'flow_duration': 5.2}
    b_res = await async_client.post('/api/v1/detection/classify', json=benign_flow)
    assert b_res.status_code == 200
    b_data = b_res.json()
    assert b_data['is_attack'] is False
    assert b_data['prediction_label'] == 'BENIGN'
    attack_flow = {'source_ip': '192.168.1.105', 'destination_ip': '10.0.0.5', 'destination_port': 4444, 'protocol': 'TCP', 'packet_length': 1420, 'flow_duration': 18.4}
    a_res = await async_client.post('/api/v1/detection/classify', json=attack_flow)
    assert a_res.status_code == 200
    a_data = a_res.json()
    assert a_data['is_attack'] is True
    assert a_data['attack_category'] == 'Metasploit-Reverse-Shell'
    assert a_data['confidence'] >= 0.95
    alert_res = await async_client.get('/api/v1/alerts')
    assert alert_res.status_code == 200
    alerts = alert_res.json()
    assert len(alerts) >= 1
    top_alert = alerts[0]
    assert 'Metasploit' in top_alert['title']
    assert top_alert['status'] == 'new'
    alert_id = top_alert['id']
    patch_res = await async_client.patch(f'/api/v1/alerts/{alert_id}', json={'status': 'resolved', 'notes': 'Host quarantined via automated iptables block.'})
    assert patch_res.status_code == 200
    updated_alert = patch_res.json()
    assert updated_alert['status'] == 'resolved'
    events_res = await async_client.get('/api/v1/detection/events?is_attack=true')
    assert events_res.status_code == 200
    events = events_res.json()
    assert len(events) >= 1
    assert all((e['is_attack'] is True for e in events))
