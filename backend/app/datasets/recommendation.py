from typing import Dict, Any, List, Optional
from backend.app.datasets.catalog import DATASET_CATALOG, DatasetCatalogItem

class DatasetRecommendationEngine:

    @staticmethod
    def recommend(topology: str='enterprise', threat_focus: str='all_round', target_model: str='neural_1dcnn') -> List[Dict[str, Any]]:
        results = []
        for cat_id, cat_item in DATASET_CATALOG.items():
            threat_score, threat_reason = DatasetRecommendationEngine._score_threat_alignment(cat_id, cat_item, threat_focus)
            topo_score, topo_reason = DatasetRecommendationEngine._score_topology_alignment(cat_id, cat_item, topology)
            feat_score = min(round(cat_item.feature_count / 88.0 * 20.0, 1), 20.0)
            resource_score = 15.0 if cat_item.download_size_sample_mb <= 3.5 else 13.0
            total_score = round(threat_score + topo_score + feat_score + resource_score, 1)
            total_pct = min(int(round(total_score)), 100)
            pros, cons, recommended_model, prep_strategy = DatasetRecommendationEngine._get_dataset_insights(cat_id, target_model)
            results.append({'dataset_id': cat_id, 'name': cat_item.name, 'full_title': cat_item.full_title, 'institution': cat_item.institution, 'match_score': total_pct, 'threat_alignment_score': threat_score, 'topology_alignment_score': topo_score, 'feature_richness_score': feat_score, 'resource_feasibility_score': resource_score, 'primary_reason': f'{threat_reason} {topo_reason}', 'recommended_model': recommended_model, 'recommended_preprocessing': prep_strategy, 'feature_count': cat_item.feature_count, 'sample_size_mb': cat_item.download_size_sample_mb, 'attack_categories_count': len(cat_item.attack_categories), 'pros': pros, 'cons': cons, 'suitability': 'Optimal Match' if total_pct >= 90 else 'Strong Contender' if total_pct >= 80 else 'Alternative Baseline'})
        results.sort(key=lambda x: x['match_score'], reverse=True)
        return results

    @staticmethod
    def _score_threat_alignment(cat_id: str, item: DatasetCatalogItem, threat_focus: str) -> tuple[float, str]:
        focus = threat_focus.lower()
        if focus in ['dos', 'ddos']:
            if cat_id == 'cic-ddos2019':
                return (40.0, 'Includes 12 dedicated reflection & application DDoS vectors (NTP, DNS, LDAP, SYN, UDP).')
            elif cat_id in ['cic-ids2017', 'cse-cic-ids2018']:
                return (36.0, 'Substantial high-volume DoS/DDoS coverage (Hulk, GoldenEye, Slowloris, LOIC, HOIC).')
            elif cat_id == 'bot-iot':
                return (34.0, 'High-frequency TCP/UDP DDoS attacks from distributed IoT botnets.')
            return (28.0, 'Basic DoS flow representation available.')
        elif focus in ['botnet', 'malware']:
            if cat_id in ['bot-iot', 'ton-iot']:
                return (40.0, 'Purpose-built for IoT botnet propagation, C2 command telemetry, and ransomware.')
            elif cat_id in ['cic-ids2017', 'cse-cic-ids2018']:
                return (32.0, 'Covers Ares Botnet and infiltration scenarios.')
            return (26.0, 'Covers Worms and Shellcode variants.')
        elif focus in ['reconnaissance', 'scanning']:
            if cat_id in ['unsw-nb15', 'cic-ids2017']:
                return (39.0, 'Extensive PortScan, OS fingerprinting, and probe behavior.')
            elif cat_id == 'ton-iot':
                return (36.0, 'Includes horizontal & vertical scanning in heterogeneous IoT networks.')
            return (30.0, 'General reconnaissance telemetry included.')
        elif focus in ['bruteforce', 'credential']:
            if cat_id in ['cic-ids2017', 'cse-cic-ids2018']:
                return (39.0, 'Dedicated Patator SSH/FTP dictionary attacks and web login brute force.')
            elif cat_id == 'ton-iot':
                return (35.0, 'Contains credential stuffing and password guessing traffic.')
            return (28.0, 'Standard authentication protocol features.')
        elif focus in ['web', 'injection']:
            if cat_id in ['cic-ids2017', 'cse-cic-ids2018', 'ton-iot']:
                return (39.0, 'Real SQL Injection, XSS, and Web RCE attack flows.')
            elif cat_id == 'unsw-nb15':
                return (34.0, 'Covers Fuzzers and Exploits targeting web applications.')
            return (26.0, 'Limited application layer payload features.')
        else:
            if cat_id in ['cic-ids2017', 'cse-cic-ids2018']:
                return (39.0, 'Comprehensive 14+ category cyber kill-chain attack suite.')
            elif cat_id == 'unsw-nb15':
                return (38.0, 'Balanced 9 modern attack families with realistic benign traffic.')
            elif cat_id == 'ton-iot':
                return (35.0, 'Multi-tier Industry 4.0 telemetry across cloud, fog, and edge.')
            return (32.0, 'Solid general intrusion detection benchmark.')

    @staticmethod
    def _score_topology_alignment(cat_id: str, item: DatasetCatalogItem, topology: str) -> tuple[float, str]:
        topo = topology.lower()
        if topo in ['iot', 'industrial', 'embedded']:
            if cat_id == 'ton-iot':
                return (25.0, 'Multi-tier IoT/IIoT testbed with MQTT, Modbus, and smart grid protocols.')
            elif cat_id == 'bot-iot':
                return (24.0, 'Smart home sensor testbed with Node-RED and MQTT broker.')
            return (14.0, 'Generic enterprise topology, lacking IoT device telemetry.')
        elif topo in ['cloud', 'vpc', 'kubernetes']:
            if cat_id == 'cse-cic-ids2018':
                return (25.0, 'Native AWS EC2 infrastructure with 500 victim nodes across 5 departments.')
            elif cat_id == 'cic-ids2017':
                return (21.0, 'Enterprise campus topology adaptable to virtualized enterprise networks.')
            return (16.0, 'Captured in physical testbed rather than public cloud.')
        elif topo in ['enterprise', 'lan', 'campus']:
            if cat_id in ['cic-ids2017', 'unsw-nb15']:
                return (25.0, 'Matches standard corporate campus network with user workstations and perimeter firewalls.')
            elif cat_id == 'cse-cic-ids2018':
                return (23.0, 'Large departmental corporate structure.')
            return (16.0, 'Specialized IoT testbed environment.')
        else:
            if cat_id in ['cic-ddos2019', 'cse-cic-ids2018']:
                return (24.0, 'High throughput volumetric flow dynamics typical of core switches.')
            return (19.0, 'Moderate traffic rate environment.')

    @staticmethod
    def _get_dataset_insights(cat_id: str, target_model: str) -> tuple[List[str], List[str], str, str]:
        if cat_id == 'unsw-nb15':
            return (['Contemporary attack techniques (Fuzzers, Shellcode, Worms)', 'Realistic low-latency flow features', 'Manageable feature dimensionality (44 features)'], ['Substantial class imbalance on rare attacks (Worms < 1%)', 'Requires protocol and state categorical encoding'], 'PyTorch 1D-CNN (Temporal Conv1D over normalized flow attributes)', 'RobustScaler + OneHotEncoder (proto, service, state) + Median Imputation')
        elif cat_id == 'cic-ids2017':
            return (['Extensive bidirectional flow timing metrics from CICFlowMeter', 'Broad 15-class attack representation', 'Widely adopted international benchmark'], ['Infinite values present in Flow Bytes/s and Packets/s', '8 zero-variance features requiring pruning'], 'PyTorch 1D-CNN / Residual MLP (Hardware GPU Accelerated)', 'StandardScaler + Infinite Value Clipping (99.9th percentile) + VarianceThreshold')
        elif cat_id == 'cse-cic-ids2018':
            return (['Large-scale AWS cloud testbed with 500+ endpoints', 'Modern volumetric DDoS tools (LOIC, HOIC)', 'Clear enterprise department separation'], ['Very large original file sizes (sample slices recommended on 16GB RAM)', 'Requires memory-efficient chunked loading'], 'Deep MLP / LightGBM Classifier', 'RobustScaler + MinSegSize Filtering + Stratified K-Fold')
        elif cat_id == 'bot-iot':
            return (['Authentic IoT smart home and MQTT protocol telemetry', 'High-frequency botnet attack bursts', 'Ideal for edge IDS model deployment'], ['Extreme imbalance (DDoS/DoS dominates > 95% of attack traffic)', 'Requires focal loss or class re-weighting'], 'Lightweight PyTorch MLP / Random Forest (Low-power edge inference)', 'MinMaxScaler + Weighted CrossEntropyLoss + IP Address Hashing')
        elif cat_id == 'cic-ddos2019':
            return (['Exhaustive 12-protocol reflection DDoS attack coverage', 'Modern amplification vectors (SSDP, TFTP, LDAP)', 'High-resolution packet inter-arrival statistics'], ['Focused exclusively on DDoS (lacks web and exploit variety)', 'Requires large batch sizes for gradient smoothing'], 'PyTorch 1D-CNN (Volumetric flood classifier)', 'StandardScaler + Batch Normalization + AdamW (lr=0.001)')
        else:
            return (['Multi-tier Industry 4.0 data across cloud, fog, and edge', 'Diverse attack vectors including ransomware and injection', 'Real Zeek telemetry with DNS and HTTP attributes'], ['Mixed categorical-numeric data types requiring careful encoding', 'Requires handling heterogeneous sensor sampling rates'], 'PyTorch Multi-Task Neural Classifier', 'OneHotEncoder (conn_state, proto, service) + RobustScaler')
