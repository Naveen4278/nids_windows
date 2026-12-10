import re
import math
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple
from backend.app.datasets.catalog import CANONICAL_ATTACK_TAXONOMY, DATASET_CATALOG

class DatasetInspector:
    TARGET_CANDIDATE_KEYWORDS = ['label', 'attack_cat', 'category', 'type', 'class', 'target', 'attack', 'subcategory', 'detailed-label', 'label_binary', 'label_multi']

    @staticmethod
    def inspect_file(file_path: str, user_specified_target: Optional[str]=None, max_rows_sample: Optional[int]=50000) -> Dict[str, Any]:
        delimiter = DatasetInspector._detect_delimiter(file_path)
        df = pd.read_csv(file_path, delimiter=delimiter, nrows=max_rows_sample, low_memory=False, encoding_errors='replace')
        if df.empty:
            raise ValueError('Dataset is empty. No records found.')
        total_rows = len(df)
        if max_rows_sample and total_rows == max_rows_sample:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                total_rows = sum((1 for _ in f)) - 1
        feature_count = len(df.columns)
        memory_mb = round(float(df.memory_usage(deep=True).sum()) / (1024 * 1024), 2)
        target_info = DatasetInspector.identify_target_column(df, user_specified_target)
        target_col = target_info['selected_target']
        col_types, col_summaries, inf_counts, missing_counts = DatasetInspector._analyze_columns(df)
        dup_count = int(df.duplicated().sum())
        dup_pct = round(dup_count / len(df) * 100, 2) if len(df) > 0 else 0.0
        total_missing = sum(missing_counts.values())
        total_inf = sum(inf_counts.values())
        total_cells = len(df) * feature_count
        missing_pct = round(total_missing / max(total_cells, 1) * 100, 2)
        class_dist, attack_coverage = DatasetInspector._analyze_target_and_coverage(df, target_col)
        quality_score = DatasetInspector._compute_quality_score(missing_pct=missing_pct, dup_pct=dup_pct, total_inf=total_inf, has_valid_target=bool(target_col), class_count=len(class_dist) if class_dist else 0)
        return {'row_count': total_rows, 'feature_count': feature_count, 'memory_footprint_mb': memory_mb, 'delimiter': delimiter, 'column_names': list(df.columns), 'column_types': col_types, 'summary_statistics': col_summaries, 'missing_values_count': missing_counts, 'missing_percentage': missing_pct, 'infinite_values_count': inf_counts, 'total_infinite_values': total_inf, 'duplicate_count': dup_count, 'duplicate_percentage': dup_pct, 'target_identification': target_info, 'target_column': target_col, 'class_distribution': class_dist, 'attack_coverage': attack_coverage, 'quality_score': quality_score}

    @staticmethod
    def _detect_delimiter(file_path: str) -> str:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            first_line = f.readline()
        if '\t' in first_line and first_line.count('\t') > first_line.count(','):
            return '\t'
        if ';' in first_line and first_line.count(';') > first_line.count(','):
            return ';'
        return ','

    @staticmethod
    def identify_target_column(df: pd.DataFrame, user_specified_target: Optional[str]=None) -> Dict[str, Any]:
        if user_specified_target and user_specified_target in df.columns:
            return {'selected_target': user_specified_target, 'confidence_score': 1.0, 'reason': 'User-specified target column.', 'candidates': [user_specified_target]}
        candidates = []
        for col in df.columns:
            score = 0.0
            col_lower = str(col).lower().strip().replace(' ', '_').replace('-', '_')
            for kw in DatasetInspector.TARGET_CANDIDATE_KEYWORDS:
                if col_lower == kw:
                    score += 0.6
                    break
                elif kw in col_lower:
                    score += 0.35
                    break
            n_unique = df[col].nunique(dropna=True)
            if 2 <= n_unique <= 60:
                score += 0.25
            elif n_unique > 200:
                score -= 0.4
            sample_vals = [str(v).lower() for v in df[col].dropna().unique()[:10]]
            has_cyber_keywords = any((any((k in v for k in ['benign', 'normal', 'dos', 'attack', 'exploit', 'probe', 'scan', 'bot', 'theft'])) for v in sample_vals))
            if has_cyber_keywords:
                score += 0.25
            if score > 0.3:
                candidates.append({'column': col, 'score': round(min(score, 1.0), 2), 'unique_values': n_unique, 'is_binary': n_unique == 2})
        candidates.sort(key=lambda x: x['score'], reverse=True)
        selected = candidates[0]['column'] if candidates else None
        return {'selected_target': selected, 'confidence_score': candidates[0]['score'] if candidates else 0.0, 'reason': f"Identified '{selected}' with {candidates[0]['unique_values']} unique values matching cyber taxonomy." if selected else 'No obvious target column identified. Manual specification advised.', 'candidates': [c['column'] for c in candidates]}

    @staticmethod
    def _analyze_columns(df: pd.DataFrame) -> Tuple[Dict[str, str], Dict[str, Any], Dict[str, int], Dict[str, int]]:
        col_types = {}
        col_summaries = {}
        inf_counts = {}
        missing_counts = {}
        for col in df.columns:
            series = df[col]
            missing = int(series.isna().sum())
            missing_counts[str(col)] = missing
            if pd.api.types.is_numeric_dtype(series):
                inf_count = int(np.isinf(series).sum()) if series.dtype in [np.float32, np.float64, float] else 0
                inf_counts[str(col)] = inf_count
                clean_series = series.replace([np.inf, -np.inf], np.nan).dropna()
                col_types[str(col)] = 'float' if series.dtype in [np.float32, np.float64, float] else 'integer'
                if not clean_series.empty:
                    col_summaries[str(col)] = {'min': round(float(clean_series.min()), 4), 'max': round(float(clean_series.max()), 4), 'mean': round(float(clean_series.mean()), 4), 'std': round(float(clean_series.std()), 4) if len(clean_series) > 1 else 0.0, 'median': round(float(clean_series.median()), 4), 'q25': round(float(clean_series.quantile(0.25)), 4), 'q75': round(float(clean_series.quantile(0.75)), 4)}
                else:
                    col_summaries[str(col)] = {}
            elif pd.api.types.is_bool_dtype(series):
                col_types[str(col)] = 'boolean'
                inf_counts[str(col)] = 0
                val_counts = series.value_counts().to_dict()
                col_summaries[str(col)] = {'unique': 2, 'counts': val_counts}
            else:
                col_types[str(col)] = 'categorical'
                inf_counts[str(col)] = 0
                top_vals = series.value_counts().head(5).to_dict()
                col_summaries[str(col)] = {'unique_count': int(series.nunique(dropna=True)), 'top_values': {str(k): int(v) for k, v in top_vals.items()}}
        return (col_types, col_summaries, inf_counts, missing_counts)

    @staticmethod
    def _analyze_target_and_coverage(df: pd.DataFrame, target_col: Optional[str]) -> Tuple[Dict[str, int], Dict[str, Any]]:
        if not target_col or target_col not in df.columns:
            return ({}, {'covered_categories': [], 'missing_categories': CANONICAL_ATTACK_TAXONOMY, 'coverage_ratio': 0.0})
        counts = df[target_col].value_counts().to_dict()
        class_dist = {str(k): int(v) for k, v in counts.items()}
        covered_taxonomy = set()
        details_mapping = {}
        for raw_class in class_dist.keys():
            c_lower = raw_class.lower().strip()
            mapped = 'Exploits & Shellcode'
            if any((k in c_lower for k in ['normal', 'benign', '0'])):
                mapped = 'Normal / Benign'
            elif any((k in c_lower for k in ['dos', 'ddos', 'hulk', 'slowloris', 'slowhttptest', 'goldeneye', 'loic', 'hoic'])):
                mapped = 'DoS / DDoS'
            elif any((k in c_lower for k in ['portscan', 'scan', 'reconnaissance', 'analysis', 'probe'])):
                mapped = 'Reconnaissance / Scanning'
            elif any((k in c_lower for k in ['patator', 'bruteforce', 'brute force', 'password', 'ssh', 'ftp'])):
                mapped = 'Brute Force'
            elif any((k in c_lower for k in ['web', 'xss', 'sql', 'injection', 'rce'])):
                mapped = 'Web Attacks'
            elif any((k in c_lower for k in ['bot', 'worm', 'malware', 'ransomware'])):
                mapped = 'Botnet / Malware'
            elif any((k in c_lower for k in ['backdoor', 'infiltra', 'infilter', 'theft', 'mitm'])):
                mapped = 'Infiltration / Backdoor'
            covered_taxonomy.add(mapped)
            details_mapping[raw_class] = mapped
        covered_list = sorted(list(covered_taxonomy))
        missing_list = [c for c in CANONICAL_ATTACK_TAXONOMY if c not in covered_taxonomy]
        ratio = round(len(covered_list) / len(CANONICAL_ATTACK_TAXONOMY), 2)
        attack_coverage = {'canonical_taxonomy_total': len(CANONICAL_ATTACK_TAXONOMY), 'covered_count': len(covered_list), 'coverage_ratio': ratio, 'covered_categories': covered_list, 'missing_categories': missing_list, 'class_to_taxonomy_map': details_mapping}
        return (class_dist, attack_coverage)

    @staticmethod
    def _compute_quality_score(missing_pct: float, dup_pct: float, total_inf: int, has_valid_target: bool, class_count: int) -> float:
        score = 100.0
        score -= min(missing_pct * 2.5, 30.0)
        score -= min(dup_pct * 0.5, 20.0)
        if total_inf > 0:
            score -= 10.0
        if not has_valid_target:
            score -= 40.0
        elif class_count < 2:
            score -= 30.0
        return max(round(score, 1), 0.0)
