import io
import time
import uuid
import pytest
import jwt
from backend.app.config import settings
from backend.app.core.storage import StorageManager
from backend.app.core.rate_limiter import rate_limiter
from backend.app.database.models.user import UserRole

@pytest.mark.asyncio
async def test_authentication_and_password_validation(async_client):
    unique_id = uuid.uuid4().hex[:6]
    email = f'sec_test_{unique_id}@enterprise.internal'
    password = 'CorrectHorseBatteryStaple2026!'
    reg_res = await async_client.post('/api/v1/auth/register', json={'email': email, 'full_name': 'Security Test Analyst', 'password': password, 'role': 'analyst'})
    assert reg_res.status_code == 201
    bad_login = await async_client.post('/api/v1/auth/login', json={'email': email, 'password': 'WrongPassword123!'})
    assert bad_login.status_code == 401
    assert 'Invalid email or password' in bad_login.json()['detail']
    ghost_login = await async_client.post('/api/v1/auth/login', json={'email': f'ghost_{unique_id}@nowhere.internal', 'password': password})
    assert ghost_login.status_code == 401
    good_login = await async_client.post('/api/v1/auth/login', json={'email': email, 'password': password})
    assert good_login.status_code == 200
    token = good_login.json()['access_token']
    assert token is not None

@pytest.mark.asyncio
async def test_unauthorized_and_invalid_token_access(async_client):
    res_no_token = await async_client.get('/api/v1/auth/me')
    assert res_no_token.status_code == 401
    res_bad_token = await async_client.get('/api/v1/auth/me', headers={'Authorization': 'Bearer not.a.valid.jwt'})
    assert res_bad_token.status_code == 401
    forged_token = jwt.encode({'sub': str(uuid.uuid4()), 'exp': time.time() + 3600}, 'wrong_fake_secret_key_12345678901234567890', algorithm='HS256')
    res_forged = await async_client.get('/api/v1/auth/me', headers={'Authorization': f'Bearer {forged_token}'})
    assert res_forged.status_code == 401
    expired_token = jwt.encode({'sub': str(uuid.uuid4()), 'exp': time.time() - 3600}, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    res_expired = await async_client.get('/api/v1/auth/me', headers={'Authorization': f'Bearer {expired_token}'})
    assert res_expired.status_code == 401

@pytest.mark.asyncio
async def test_role_based_access_control(async_client):
    unique = uuid.uuid4().hex[:6]
    analyst_email = f'analyst_role_{unique}@enterprise.internal'
    admin_email = f'admin_role_{unique}@enterprise.internal'
    pwd = 'StrongRolePassword2026!'
    await async_client.post('/api/v1/auth/register', json={'email': analyst_email, 'full_name': 'Analyst User', 'password': pwd, 'role': 'analyst'})
    analyst_login = await async_client.post('/api/v1/auth/login', json={'email': analyst_email, 'password': pwd})
    analyst_token = analyst_login.json()['access_token']
    await async_client.post('/api/v1/auth/register', json={'email': admin_email, 'full_name': 'Admin User', 'password': pwd, 'role': 'admin'})
    admin_login = await async_client.post('/api/v1/auth/login', json={'email': admin_email, 'password': pwd})
    admin_token = admin_login.json()['access_token']
    analyst_denied = await async_client.get('/api/v1/auth/admin-only', headers={'Authorization': f'Bearer {analyst_token}'})
    assert analyst_denied.status_code == 403
    analyst_users_denied = await async_client.get('/api/v1/auth/users', headers={'Authorization': f'Bearer {analyst_token}'})
    assert analyst_users_denied.status_code == 403
    analyst_settings_denied = await async_client.post('/api/v1/system/settings', json={'ram_limit_percent': 75.0}, headers={'Authorization': f'Bearer {analyst_token}'})
    assert analyst_settings_denied.status_code == 403
    admin_ok = await async_client.get('/api/v1/auth/admin-only', headers={'Authorization': f'Bearer {admin_token}'})
    assert admin_ok.status_code == 200
    admin_users_ok = await async_client.get('/api/v1/auth/users', headers={'Authorization': f'Bearer {admin_token}'})
    assert admin_users_ok.status_code == 200
    assert len(admin_users_ok.json()) >= 2
    admin_settings_ok = await async_client.post('/api/v1/system/settings', json={'ram_limit_percent': 87.0}, headers={'Authorization': f'Bearer {admin_token}'})
    assert admin_settings_ok.status_code == 200

def test_path_traversal_prevention_unit():
    with pytest.raises(ValueError, match='Path traversal attempt detected'):
        StorageManager.resolve_safe_path('raw', '../../../etc/passwd')
    with pytest.raises(ValueError, match='Path traversal attempt detected'):
        StorageManager.resolve_safe_path('models', '..\\..\\windows\\system32')
    with pytest.raises(ValueError, match='Path traversal attempt detected'):
        StorageManager.resolve_safe_path('raw', '/etc/shadow')
    with pytest.raises(ValueError, match='null bytes'):
        StorageManager.resolve_safe_path('reports', 'benign.csv\x00.exe')
    with pytest.raises(ValueError):
        StorageManager.resolve_safe_path('raw', '')

@pytest.mark.asyncio
async def test_file_upload_security_and_size_restrictions(async_client):
    fake_exe = io.BytesIO(b'MZ\x90\x00\x03\x00\x00\x00')
    exe_res = await async_client.post('/api/v1/datasets/upload', files={'file': ('malware.exe', fake_exe, 'application/octet-stream')}, data={'name': 'BadFile'})
    assert exe_res.status_code == 400
    assert 'Unsupported file format' in exe_res.json()['detail']
    empty_csv = io.BytesIO(b'')
    empty_res = await async_client.post('/api/v1/datasets/upload', files={'file': ('empty.csv', empty_csv, 'text/csv')}, data={'name': 'EmptyDataset'})
    assert empty_res.status_code == 400
    assert 'empty' in empty_res.json()['detail'].lower()
    traversal_csv = io.BytesIO(b'feature1,feature2,Label\n1.0,2.0,0\n')
    trav_res = await async_client.post('/api/v1/datasets/upload', files={'file': ('../../etc/passwd.csv', traversal_csv, 'text/csv')}, data={'name': 'TraversalDataset'})
    assert trav_res.status_code == 201
    assert 'passwd' in trav_res.json()['name'] or trav_res.json()['status'] == 'ready'
    large_payload = b'col1,col2,Label\n' + b'1,2,0\n' * 9000000
    over_res = await async_client.post('/api/v1/detection/batch/csv', files={'file': ('huge.csv', io.BytesIO(large_payload), 'text/csv')})
    assert over_res.status_code == 413
    assert 'exceeds maximum permitted upload limit' in over_res.json()['detail']

@pytest.mark.asyncio
async def test_defense_in_depth_security_headers(async_client):
    res = await async_client.get('/health')
    assert res.status_code == 200
    assert res.headers.get('X-Content-Type-Options') == 'nosniff'
    assert res.headers.get('X-Frame-Options') == 'DENY'
    assert res.headers.get('X-XSS-Protection') == '1; mode=block'
    assert res.headers.get('Referrer-Policy') == 'strict-origin-when-cross-origin'

@pytest.mark.asyncio
async def test_rate_limiting_protection(async_client):
    rate_limiter.reset()
    client_ip = '127.0.0.1'
    responses = []
    for _ in range(12):
        r = await async_client.post('/api/v1/auth/login', json={'email': 'nobody@nowhere.internal', 'password': 'WrongPassword'})
        responses.append(r.status_code)
    assert 429 in responses
    last_res = responses[-1]
    assert last_res == 429
    rate_limiter.reset()
