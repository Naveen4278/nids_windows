import pytest
import uuid

@pytest.mark.asyncio
async def test_auth_flow(async_client):
    run_id = uuid.uuid4().hex[:6]
    test_email = f'analyst_{run_id}@enterprise.internal'
    reg_payload = {'email': test_email, 'full_name': 'Security Analyst', 'password': 'Password123!', 'role': 'analyst'}
    res = await async_client.post('/api/v1/auth/register', json=reg_payload)
    assert res.status_code == 201
    user = res.json()
    assert user['email'] == reg_payload['email']
    assert user['role'] == 'analyst'
    dup_res = await async_client.post('/api/v1/auth/register', json=reg_payload)
    assert dup_res.status_code == 409
    bad_login = await async_client.post('/api/v1/auth/login', json={'email': reg_payload['email'], 'password': 'WrongPassword'})
    assert bad_login.status_code == 401
    login_res = await async_client.post('/api/v1/auth/login', json={'email': reg_payload['email'], 'password': reg_payload['password']})
    assert login_res.status_code == 200
    token_data = login_res.json()
    assert 'access_token' in token_data
    token = token_data['access_token']
    me_res = await async_client.get('/api/v1/auth/me', headers={'Authorization': f'Bearer {token}'})
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data['email'] == reg_payload['email']
