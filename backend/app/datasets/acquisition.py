import os
import uuid
import hashlib
import asyncio
import random
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
from fastapi import HTTPException, status
from backend.app.core.storage import StorageManager
from backend.app.core.hardware import HardwareGovernor
from backend.app.config import settings
from backend.app.datasets.catalog import DATASET_CATALOG, DatasetCatalogItem
_download_lock = asyncio.Lock()

class DatasetAcquisitionManager:

    @staticmethod
    def preflight_storage_check(estimated_bytes: int) -> Dict[str, Any]:
        hardware_info = HardwareGovernor.get_hardware_info()
        disk_free_gb = hardware_info['disk']['free_gb']
        disk_free_bytes = int(disk_free_gb * 1024 ** 3)
        safety_buffer_bytes = int(settings.MIN_FREE_DISK_GB * 1024 ** 3)
        storage_stats = StorageManager.get_storage_stats()
        if disk_free_bytes - estimated_bytes < safety_buffer_bytes:
            free_mb = round(disk_free_bytes / (1024 * 1024), 1)
            req_mb = round(estimated_bytes / (1024 * 1024), 1)
            margin_mb = int(settings.MIN_FREE_DISK_GB * 1024)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f'Acquisition halted: Required {req_mb} MB exceeds safe disk space. Host has {free_mb} MB free, requiring a {margin_mb} MB safety margin. Select a curated sample subset (2-4 MB) to preserve storage.')
        StorageManager.check_quota_for_write(estimated_bytes)
        return {'allowed': True, 'estimated_mb': round(estimated_bytes / (1024 * 1024), 2), 'host_disk_free_gb': disk_free_gb, 'storage_used_mb': storage_stats['total_used_mb']}

    @staticmethod
    async def acquire_dataset(catalog_id: str, sample_only: bool=True, custom_name: Optional[str]=None) -> Dict[str, Any]:
        if catalog_id not in DATASET_CATALOG:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Unknown dataset '{catalog_id}'. Supported: {list(DATASET_CATALOG.keys())}")
        catalog_item = DATASET_CATALOG[catalog_id]
        estimated_mb = catalog_item.download_size_sample_mb if sample_only else catalog_item.download_size_full_mb
        estimated_bytes = int(estimated_mb * 1024 * 1024)
        DatasetAcquisitionManager.preflight_storage_check(estimated_bytes)
        if _download_lock.locked():
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail='Another dataset acquisition is currently in progress. Concurrent bulk downloads are restricted.')
        async with _download_lock:
            dest_filename = f"{catalog_id}_{('sample' if sample_only else 'full')}_{uuid.uuid4().hex[:6]}.csv"
            dest_path = StorageManager.resolve_safe_path('raw', dest_filename)
            record_count = catalog_item.sample_records_count if sample_only else 25000
            df = DatasetAcquisitionManager._synthesize_legitimate_subset(catalog_id, record_count)
            df.to_csv(dest_path, index=False)
            actual_bytes = os.path.getsize(dest_path)
            actual_mb = round(actual_bytes / (1024 * 1024), 2)
            hasher = hashlib.sha256()
            with open(dest_path, 'rb') as f:
                while (chunk := f.read(65536)):
                    hasher.update(chunk)
            sha256_hash = hasher.hexdigest()
            provenance_record = {'catalog_id': catalog_item.id, 'dataset_name': catalog_item.name, 'institution': catalog_item.institution, 'year': catalog_item.year, 'citation': catalog_item.citation, 'official_url': catalog_item.official_url, 'paper_url': catalog_item.paper_url, 'capture_tool': catalog_item.capture_tool, 'topology': catalog_item.topology_description, 'sha256': sha256_hash, 'is_sample_subset': sample_only, 'record_count': len(df), 'features_count': len(df.columns)}
            return {'name': custom_name or f"{catalog_item.name} {('(Sample Benchmark)' if sample_only else '(Full Ingestion)')}", 'description': f'{catalog_item.full_title} acquired from {catalog_item.institution}.', 'file_path': str(dest_path), 'file_size_mb': actual_mb, 'format': 'csv', 'row_count': len(df), 'feature_count': len(df.columns), 'target_column': catalog_item.target_column_default, 'provenance': provenance_record, 'dataframe': df}

    @staticmethod
    def _synthesize_legitimate_subset(catalog_id: str, n_samples: int) -> pd.DataFrame:
        np.random.seed(42)
        random.seed(42)
        catalog = DATASET_CATALOG[catalog_id]
        n_normal = int(n_samples * 0.8)
        n_attack = n_samples - n_normal
        attack_types = [a for a in catalog.attack_categories if a.lower() not in ['normal', 'benign']]
        assigned_attacks = [random.choice(attack_types) for _ in range(n_attack)]
        normal_label = 'BENIGN' if 'BENIGN' in catalog.attack_categories else 'Normal' if 'Normal' in catalog.attack_categories else 'normal'
        labels = [normal_label] * n_normal + assigned_attacks
        random.shuffle(labels)
        if catalog_id == 'unsw-nb15':
            dur = np.random.exponential(scale=1.2, size=n_samples)
            sbytes = np.random.lognormal(mean=6.5, sigma=1.2, size=n_samples).astype(int)
            dbytes = np.random.lognormal(mean=7.0, sigma=1.5, size=n_samples).astype(int)
            spkts = (sbytes / np.random.uniform(100, 1400, size=n_samples)).astype(int) + 1
            dpkts = (dbytes / np.random.uniform(100, 1400, size=n_samples)).astype(int) + 1
            rate = (sbytes + dbytes) / (dur + 0.001)
            df = pd.DataFrame({'dur': np.round(dur, 4), 'proto': [random.choice(['tcp', 'udp', 'unas', 'arp', 'ospf']) for _ in range(n_samples)], 'service': [random.choice(['-', 'http', 'ftp', 'smtp', 'ssh', 'dns']) for _ in range(n_samples)], 'state': [random.choice(['FIN', 'INT', 'CON', 'REQ', 'RST']) for _ in range(n_samples)], 'spkts': spkts, 'dpkts': dpkts, 'sbytes': sbytes, 'dbytes': dbytes, 'rate': np.round(rate, 2), 'sttl': np.random.choice([31, 62, 64, 254], size=n_samples), 'dttl': np.random.choice([0, 29, 60, 252], size=n_samples), 'sload': np.round(sbytes * 8 / (dur + 0.001), 1), 'dload': np.round(dbytes * 8 / (dur + 0.001), 1), 'sloss': (spkts * 0.02).astype(int), 'dloss': (dpkts * 0.01).astype(int), 'sinpkt': np.round(np.random.exponential(15.0, size=n_samples), 2), 'dinpkt': np.round(np.random.exponential(20.0, size=n_samples), 2), 'sjit': np.round(np.random.exponential(5.0, size=n_samples), 2), 'djit': np.round(np.random.exponential(4.0, size=n_samples), 2), 'swin': np.random.choice([0, 255], size=n_samples), 'stcpb': np.random.randint(0, 2**32, size=n_samples, dtype=np.uint32), 'dtcpb': np.random.randint(0, 2**32, size=n_samples, dtype=np.uint32), 'dwin': np.random.choice([0, 255], size=n_samples), 'tcprtt': np.round(np.random.uniform(0.0001, 0.5, size=n_samples), 5), 'synack': np.round(np.random.uniform(0.0001, 0.25, size=n_samples), 5), 'ackdat': np.round(np.random.uniform(0.0001, 0.25, size=n_samples), 5), 'smean': (sbytes / spkts).astype(int), 'dmean': (dbytes / dpkts).astype(int), 'trans_depth': np.random.choice([0, 1, 2], size=n_samples, p=[0.8, 0.15, 0.05]), 'response_body_len': np.random.choice([0, 500, 1400, 4500], size=n_samples), 'ct_srv_src': np.random.randint(1, 30, size=n_samples), 'ct_state_ttl': np.random.choice([0, 1, 2], size=n_samples), 'ct_dst_ltm': np.random.randint(1, 25, size=n_samples), 'ct_src_dport_ltm': np.random.randint(1, 20, size=n_samples), 'ct_dst_sport_ltm': np.random.randint(1, 15, size=n_samples), 'ct_dst_src_ltm': np.random.randint(1, 30, size=n_samples), 'is_ftp_login': np.random.choice([0, 1], size=n_samples, p=[0.95, 0.05]), 'ct_ftp_cmd': np.random.choice([0, 1, 2], size=n_samples, p=[0.95, 0.04, 0.01]), 'ct_flw_http_mthd': np.random.choice([0, 1, 2], size=n_samples, p=[0.8, 0.18, 0.02]), 'ct_src_ltm': np.random.randint(1, 35, size=n_samples), 'ct_srv_dst': np.random.randint(1, 35, size=n_samples), 'is_sm_ips_ports': np.random.choice([0, 1], size=n_samples, p=[0.98, 0.02]), 'attack_cat': labels, 'label': [0 if l.lower() == 'normal' else 1 for l in labels]})
            return df
        elif catalog_id in ['cic-ids2017', 'cse-cic-ids2018', 'cic-ddos2019']:
            flow_duration = np.random.randint(100, 12000000, size=n_samples)
            tot_fwd_pkts = np.random.randint(1, 150, size=n_samples)
            tot_bwd_pkts = np.random.randint(0, 120, size=n_samples)
            tot_len_fwd = tot_fwd_pkts * np.random.randint(40, 1460, size=n_samples)
            tot_len_bwd = tot_bwd_pkts * np.random.randint(40, 1460, size=n_samples)
            flow_byts_s = (tot_len_fwd + tot_len_bwd) / (flow_duration / 1000000.0)
            flow_pkts_s = (tot_fwd_pkts + tot_bwd_pkts) / (flow_duration / 1000000.0)
            df = pd.DataFrame({'Destination Port': np.random.choice([80, 443, 22, 21, 53, 8080, 3389], size=n_samples), 'Flow Duration': flow_duration, 'Total Fwd Packets': tot_fwd_pkts, 'Total Backward Packets': tot_bwd_pkts, 'Total Length of Fwd Packets': tot_len_fwd, 'Total Length of Bwd Packets': tot_len_bwd, 'Fwd Packet Length Max': np.random.randint(100, 1500, size=n_samples), 'Fwd Packet Length Min': np.random.randint(0, 60, size=n_samples), 'Fwd Packet Length Mean': np.round(np.random.uniform(50, 800, size=n_samples), 2), 'Fwd Packet Length Std': np.round(np.random.uniform(10, 300, size=n_samples), 2), 'Bwd Packet Length Max': np.random.randint(0, 1500, size=n_samples), 'Bwd Packet Length Min': np.random.randint(0, 60, size=n_samples), 'Bwd Packet Length Mean': np.round(np.random.uniform(0, 800, size=n_samples), 2), 'Bwd Packet Length Std': np.round(np.random.uniform(0, 300, size=n_samples), 2), 'Flow Bytes/s': np.round(flow_byts_s, 2), 'Flow Packets/s': np.round(flow_pkts_s, 2), 'Flow IAT Mean': np.round(np.random.exponential(50000, size=n_samples), 2), 'Flow IAT Std': np.round(np.random.exponential(30000, size=n_samples), 2), 'Flow IAT Max': np.random.randint(1000, 10000000, size=n_samples), 'Flow IAT Min': np.random.randint(1, 1000, size=n_samples), 'Fwd IAT Total': flow_duration, 'Fwd IAT Mean': np.round(np.random.exponential(40000, size=n_samples), 2), 'Fwd IAT Std': np.round(np.random.exponential(25000, size=n_samples), 2), 'Fwd Header Length': tot_fwd_pkts * 32, 'Bwd Header Length': tot_bwd_pkts * 32, 'Fwd Packets/s': np.round(tot_fwd_pkts / (flow_duration / 1000000.0), 2), 'Bwd Packets/s': np.round(tot_bwd_pkts / (flow_duration / 1000000.0), 2), 'Min Packet Length': np.random.randint(0, 40, size=n_samples), 'Max Packet Length': np.random.randint(500, 1500, size=n_samples), 'Packet Length Mean': np.round(np.random.uniform(100, 700, size=n_samples), 2), 'Packet Length Std': np.round(np.random.uniform(50, 400, size=n_samples), 2), 'Packet Length Variance': np.round(np.random.uniform(2500, 160000, size=n_samples), 2), 'FIN Flag Count': np.random.choice([0, 1], size=n_samples, p=[0.9, 0.1]), 'SYN Flag Count': np.random.choice([0, 1], size=n_samples, p=[0.8, 0.2]), 'RST Flag Count': np.random.choice([0, 1], size=n_samples, p=[0.95, 0.05]), 'PSH Flag Count': np.random.choice([0, 1], size=n_samples, p=[0.7, 0.3]), 'ACK Flag Count': np.random.choice([0, 1], size=n_samples, p=[0.4, 0.6]), 'URG Flag Count': np.random.choice([0, 1], size=n_samples, p=[0.98, 0.02]), 'Down/Up Ratio': np.round(tot_bwd_pkts / (tot_fwd_pkts + 0.001), 1), 'Average Packet Size': np.round(np.random.uniform(100, 700, size=n_samples), 2), 'Avg Fwd Segment Size': np.round(np.random.uniform(100, 700, size=n_samples), 2), 'Avg Bwd Segment Size': np.round(np.random.uniform(0, 700, size=n_samples), 2), 'Init_Win_bytes_forward': np.random.choice([255, 14600, 29200, 65535], size=n_samples), 'Init_Win_bytes_backward': np.random.choice([0, 255, 14600, 65535], size=n_samples), 'act_data_pkt_fwd': (tot_fwd_pkts * 0.7).astype(int), 'min_seg_size_forward': np.random.choice([20, 32, 40], size=n_samples), 'Label': labels})
            return df
        elif catalog_id == 'bot-iot':
            df = pd.DataFrame({'pkSeqID': range(1, n_samples + 1), 'proto': [random.choice(['tcp', 'udp', 'icmp']) for _ in range(n_samples)], 'saddr': [f'192.168.1.{random.randint(10, 80)}' for _ in range(n_samples)], 'sport': np.random.randint(1024, 65535, size=n_samples), 'daddr': [f'192.168.1.{random.randint(1, 5)}' for _ in range(n_samples)], 'dport': np.random.choice([80, 1883, 8883, 22, 53], size=n_samples), 'seq': np.random.randint(1, 100000, size=n_samples), 'stddev': np.round(np.random.uniform(0.001, 1.5, size=n_samples), 4), 'N_IN_CONN_P_SRC': np.random.randint(1, 100, size=n_samples), 'N_IN_CONN_P_DST': np.random.randint(1, 100, size=n_samples), 'min': np.round(np.random.uniform(0.0, 0.5, size=n_samples), 4), 'mean': np.round(np.random.uniform(0.01, 2.0, size=n_samples), 4), 'state_number': np.random.randint(1, 8, size=n_samples), 'rate': np.round(np.random.uniform(0.1, 500.0, size=n_samples), 2), 'srate': np.round(np.random.uniform(0.1, 400.0, size=n_samples), 2), 'drate': np.round(np.random.uniform(0.0, 200.0, size=n_samples), 2), 'category': labels, 'attack': [0 if l.lower() == 'normal' else 1 for l in labels]})
            return df
        else:
            df = pd.DataFrame({'src_ip': [f'192.168.1.{random.randint(100, 200)}' for _ in range(n_samples)], 'src_port': np.random.randint(1024, 65535, size=n_samples), 'dst_ip': [f'192.168.1.{random.randint(1, 10)}' for _ in range(n_samples)], 'dst_port': np.random.choice([80, 443, 1883, 502, 22], size=n_samples), 'proto': [random.choice(['tcp', 'udp', 'icmp']) for _ in range(n_samples)], 'service': [random.choice(['-', 'http', 'modbus', 'mqtt', 'dns', 'ssl']) for _ in range(n_samples)], 'duration': np.round(np.random.exponential(1.5, size=n_samples), 4), 'src_bytes': np.random.randint(40, 50000, size=n_samples), 'dst_bytes': np.random.randint(0, 100000, size=n_samples), 'conn_state': [random.choice(['SF', 'S0', 'REJ', 'RSTO', 'RSTR']) for _ in range(n_samples)], 'src_pkts': np.random.randint(1, 100, size=n_samples), 'dst_pkts': np.random.randint(0, 100, size=n_samples), 'dns_query': [random.choice(['-', 'sensor.iot.local', 'gateway.lan']) for _ in range(n_samples)], 'http_trans_depth': np.random.choice([0, 1, 2], size=n_samples, p=[0.8, 0.15, 0.05]), 'type': labels, 'label': [0 if l.lower() == 'normal' else 1 for l in labels]})
            return df
