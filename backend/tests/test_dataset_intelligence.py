import io
import pytest
from httpx import AsyncClient, ASGITransport
from backend.app.main import app
from backend.app.datasets.catalog import DATASET_CATALOG

@pytest.mark.asyncio
async def test_dataset_catalog_listing():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as client:
        res = await client.get('/api/v1/datasets/catalog')
        assert res.status_code == 200
        catalog = res.json()
        assert len(catalog) == 6
        catalog_ids = {c['id'] for c in catalog}
        expected_ids = {'unsw-nb15', 'cic-ids2017', 'cse-cic-ids2018', 'bot-iot', 'cic-ddos2019', 'ton-iot'}
        assert catalog_ids == expected_ids
        for item in catalog:
            assert item['full_title']
            assert item['institution']
            assert item['citation']
            assert item['official_url'].startswith('http')
            assert item['download_size_sample_mb'] > 0
            assert item['feature_count'] >= 40

@pytest.mark.asyncio
async def test_dataset_acquisition_and_deep_inspection():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as client:
        acquire_res = await client.post('/api/v1/datasets/acquire', json={'catalog_id': 'unsw-nb15', 'sample_only': True})
        assert acquire_res.status_code == 201
        data = acquire_res.json()
        dataset_id = data['id']
        assert data['name'] == 'UNSW-NB15 (Sample Benchmark)'
        assert data['format'] == 'csv'
        assert data['row_count'] == 3500
        assert data['feature_count'] == 44
        assert data['target_column'] == 'attack_cat'
        assert data['provenance']['sha256']
        assert data['metadata_rel']['quality_score'] == 100.0
        inspect_res = await client.get(f'/api/v1/datasets/{dataset_id}/inspect')
        assert inspect_res.status_code == 200
        inspection = inspect_res.json()
        assert inspection['row_count'] == 3500
        assert inspection['feature_count'] == 44
        assert inspection['missing_percentage'] == 0.0
        assert inspection['duplicate_count'] == 0
        assert inspection['total_infinite_values'] == 0
        assert inspection['target_identification']['selected_target'] == 'attack_cat'
        assert 'Normal' in inspection['class_distribution']
        assert 'DoS' in inspection['class_distribution']
        assert len(inspection['attack_coverage']['covered_categories']) >= 6
        prov_res = await client.get(f'/api/v1/datasets/{dataset_id}/provenance')
        assert prov_res.status_code == 200
        prov = prov_res.json()
        assert prov['provenance']['dataset_name'] == 'UNSW-NB15'
        assert 'UNSW Canberra' in prov['provenance']['institution']

@pytest.mark.asyncio
async def test_manual_csv_upload_and_validation():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as client:
        csv_content = 'duration,protocol,service,src_bytes,dst_bytes,Label\n0.15,TCP,HTTP,1200,4500,BENIGN\n1.20,TCP,SSH,85000,100,SSH-Patator\n0.05,UDP,DNS,64,128,BENIGN\n0.90,TCP,HTTP,400,0,DoS-Hulk\n'.encode('utf-8')
        files = {'file': ('enterprise_edge_sniff.csv', csv_content, 'text/csv')}
        data = {'name': 'Integration Manual Upload Dataset', 'description': 'Manual edge firewall capture', 'target_column': 'Label'}
        res = await client.post('/api/v1/datasets/upload', data=data, files=files)
        assert res.status_code == 201
        uploaded = res.json()
        assert uploaded['name'] == 'Integration Manual Upload Dataset'
        assert uploaded['row_count'] == 4
        assert uploaded['feature_count'] == 6
        assert uploaded['target_column'] == 'Label'
        assert uploaded['metadata_rel']['class_distribution']['BENIGN'] == 2
        assert uploaded['metadata_rel']['class_distribution']['DoS-Hulk'] == 1

@pytest.mark.asyncio
async def test_dataset_comparison_and_merge_policy_enforcement():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as client:
        ds_a_res = await client.post('/api/v1/datasets/acquire', json={'catalog_id': 'unsw-nb15', 'sample_only': True})
        ds_b_res = await client.post('/api/v1/datasets/acquire', json={'catalog_id': 'cic-ids2017', 'sample_only': True})
        id_a = ds_a_res.json()['id']
        id_b = ds_b_res.json()['id']
        comp_res = await client.post('/api/v1/datasets/compare', json={'dataset_ids': [id_a, id_b]})
        assert comp_res.status_code == 200
        comparison = comp_res.json()
        assert comparison['dataset_count'] == 2
        assert comparison['merge_safety']['merge_compatible'] is False
        assert 'STRICT MERGE POLICY ENFORCED' in comparison['merge_safety']['warning_message']
        matrix = comparison['attack_taxonomy_coverage_matrix']
        assert 'Normal / Benign' in matrix
        assert 'DoS / DDoS' in matrix

@pytest.mark.asyncio
async def test_dataset_recommendation_scoring_and_explanations():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as client:
        res_dos = await client.post('/api/v1/datasets/recommend', json={'topology': 'enterprise', 'threat_focus': 'dos', 'target_model': 'neural_1dcnn'})
        assert res_dos.status_code == 200
        recs_dos = res_dos.json()
        assert len(recs_dos) == 6
        top_dos = recs_dos[0]
        assert top_dos['match_score'] >= 90
        assert 'DoS' in top_dos['primary_reason']
        assert top_dos['recommended_model']
        res_iot = await client.post('/api/v1/datasets/recommend', json={'topology': 'iot', 'threat_focus': 'botnet', 'target_model': 'neural_1dcnn'})
        assert res_iot.status_code == 200
        recs_iot = res_iot.json()
        top_iot_names = [recs_iot[0]['dataset_id'], recs_iot[1]['dataset_id']]
        assert 'bot-iot' in top_iot_names or 'ton-iot' in top_iot_names

@pytest.mark.asyncio
async def test_dataset_selection_lifecycle():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url='http://test') as client:
        acquire_res = await client.post('/api/v1/datasets/acquire', json={'catalog_id': 'ton-iot', 'sample_only': True})
        ds_id = acquire_res.json()['id']
        sel_res = await client.post(f'/api/v1/datasets/{ds_id}/select')
        assert sel_res.status_code == 200
        assert sel_res.json()['is_selected'] is True
        active_res = await client.get('/api/v1/datasets/selected')
        assert active_res.status_code == 200
        assert active_res.json()['id'] == ds_id
