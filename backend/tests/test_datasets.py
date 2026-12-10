import pytest
import io

from backend.app.config import settings
from backend.app.datasets.acquisition import DatasetAcquisitionManager


def test_unsw_sample_uses_unsigned_tcp_sequence_numbers():
    dataset = DatasetAcquisitionManager._synthesize_legitimate_subset("unsw-nb15", 10)

    assert dataset["stcpb"].dtype == "uint32"
    assert dataset["dtcpb"].dtype == "uint32"
    assert dataset["stcpb"].max() < 2**32
    assert dataset["dtcpb"].max() < 2**32


@pytest.mark.asyncio
async def test_dataset_list_indexes_raw_csv_files_once(async_client, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_ROOT", tmp_path)
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    contents = "duration,Label\n1,Normal\n2,Attack\n"
    (raw_dir / "raw_one.csv").write_text(contents, encoding="utf-8")
    (raw_dir / "raw_two.csv").write_text(contents, encoding="utf-8")

    first_response = await async_client.get("/api/v1/datasets?page=1&page_size=100")
    assert first_response.status_code == 200
    first_data = first_response.json()
    indexed_names = {item["name"] for item in first_data["items"]}
    assert {"raw_one", "raw_two"} <= indexed_names

    second_response = await async_client.get("/api/v1/datasets?page=1&page_size=100")
    assert second_response.status_code == 200
    assert second_response.json()["total"] == first_data["total"]


@pytest.mark.asyncio
async def test_dataset_lifecycle_and_upload(async_client):
    csv_content = b'duration,protocol,service,src_bytes,dst_bytes,Label\n0,tcp,http,180,450,BENIGN\n1,tcp,smtp,220,510,BENIGN\n'
    files = {'file': ('test_cic_ids.csv', io.BytesIO(csv_content), 'text/csv')}
    data = {'name': 'Integration-Test-Dataset', 'description': 'Synthetic dataset for integration validation', 'target_column': 'Label'}
    res = await async_client.post('/api/v1/datasets/upload', data=data, files=files)
    assert res.status_code == 201
    dataset = res.json()
    assert dataset['name'] == data['name']
    assert dataset['format'] == 'csv'
    assert dataset['row_count'] >= 2
    assert dataset['feature_count'] == 6
    ds_id = dataset['id']
    get_res = await async_client.get(f'/api/v1/datasets/{ds_id}')
    assert get_res.status_code == 200
    details = get_res.json()
    assert details['metadata_rel'] is not None
    assert 'Label' in details['metadata_rel']['column_names']
    bad_files = {'file': ('../../../etc/passwd.exe', io.BytesIO(b'malicious'), 'application/octet-stream')}
    bad_res = await async_client.post('/api/v1/datasets/upload', data={'name': 'BadFile'}, files=bad_files)
    assert bad_res.status_code == 400
    prep_payload = {'scaler_type': 'standard', 'encoding_type': 'onehot', 'imputation_strategy': 'median', 'train_ratio': 0.7, 'val_ratio': 0.15, 'test_ratio': 0.15}
    prep_res = await async_client.post(f'/api/v1/datasets/{ds_id}/preprocess', json=prep_payload)
    assert prep_res.status_code == 202
    prep_data = prep_res.json()
    assert prep_data['dataset_id'] == ds_id
    assert prep_data['status'] == 'completed'
    runs_res = await async_client.get('/api/v1/datasets/preprocessing/runs')
    assert runs_res.status_code == 200
    assert len(runs_res.json()) >= 1
    del_res = await async_client.delete(f'/api/v1/datasets/{ds_id}')
    assert del_res.status_code == 204
    verify_del = await async_client.get(f'/api/v1/datasets/{ds_id}')
    assert verify_del.status_code == 404
