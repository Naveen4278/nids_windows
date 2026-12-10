from typing import Dict, Any, List
from backend.app.datasets.catalog import CANONICAL_ATTACK_TAXONOMY

class DatasetComparisonEngine:

    @staticmethod
    def compare_datasets(dataset_profiles: List[Dict[str, Any]]) -> Dict[str, Any]:
        if len(dataset_profiles) < 2:
            raise ValueError('At least 2 datasets are required for comparison.')
        if len(dataset_profiles) > 4:
            raise ValueError('A maximum of 4 datasets can be compared simultaneously.')
        col_sets = [set(ds.get('column_names') or []) for ds in dataset_profiles]
        all_features = set.union(*col_sets) if col_sets else set()
        shared_features = set.intersection(*col_sets) if col_sets else set()
        pairwise_compat = {}
        for i in range(len(dataset_profiles)):
            for j in range(i + 1, len(dataset_profiles)):
                ds_a = dataset_profiles[i]
                ds_b = dataset_profiles[j]
                set_a = set(ds_a.get('column_names') or [])
                set_b = set(ds_b.get('column_names') or [])
                intersection_len = len(set_a.intersection(set_b))
                union_len = len(set_a.union(set_b))
                jaccard = round(intersection_len / max(union_len, 1) * 100, 1)
                pair_key = f"{ds_a['name']} vs {ds_b['name']}"
                pairwise_compat[pair_key] = {'dataset_a': ds_a['name'], 'dataset_b': ds_b['name'], 'shared_columns_count': intersection_len, 'jaccard_similarity_pct': jaccard, 'is_compatible': jaccard >= 90.0}
        min_jaccard = min([p['jaccard_similarity_pct'] for p in pairwise_compat.values()]) if pairwise_compat else 0.0
        merge_compatible = min_jaccard >= 90.0
        if not merge_compatible:
            merge_warning = f'STRICT MERGE POLICY ENFORCED: Incompatible feature schemas detected (Minimum overlap: {min_jaccard}%). These datasets use different network telemetry extractors (e.g. Argus / IXIA vs CICFlowMeter). Merging them directly will create sparse null attributes and compromise model training stability. Train separate models or standardize with an external flow feature adapter.'
        else:
            merge_warning = 'Datasets share identical or >90% compatible feature schemas. Federated aggregation is feasible.'
        coverage_matrix = {}
        for category in CANONICAL_ATTACK_TAXONOMY:
            coverage_matrix[category] = {}
            for ds in dataset_profiles:
                covered = ds.get('attack_coverage', {}).get('covered_categories', [])
                coverage_matrix[category][ds['name']] = category in covered
        comparison_table = []
        for ds in dataset_profiles:
            unique_to_this = set(ds.get('column_names') or []) - (set.union(*[set(other.get('column_names') or []) for other in dataset_profiles if other['id'] != ds['id']]) if len(dataset_profiles) > 1 else set())
            comparison_table.append({'id': str(ds.get('id')), 'name': ds.get('name'), 'format': ds.get('format', 'csv').upper(), 'file_size_mb': ds.get('file_size_mb', 0.0), 'row_count': ds.get('row_count', 0), 'feature_count': ds.get('feature_count', 0), 'target_column': ds.get('target_column'), 'quality_score': ds.get('quality_score', 0.0), 'missing_percentage': ds.get('missing_percentage', 0.0), 'duplicate_percentage': ds.get('duplicate_percentage', 0.0), 'covered_attack_categories': len(ds.get('attack_coverage', {}).get('covered_categories', [])), 'exclusive_features_count': len(unique_to_this)})
        return {'dataset_count': len(dataset_profiles), 'datasets': comparison_table, 'feature_analysis': {'total_unique_features_across_all': len(all_features), 'shared_features_count': len(shared_features), 'shared_features_sample': sorted(list(shared_features))[:20], 'pairwise_compatibility': pairwise_compat}, 'merge_safety': {'merge_compatible': merge_compatible, 'minimum_jaccard_overlap_pct': min_jaccard, 'warning_message': merge_warning}, 'attack_taxonomy_coverage_matrix': coverage_matrix}
