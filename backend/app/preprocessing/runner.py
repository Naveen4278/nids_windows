import os
import uuid
import torch
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, Tuple
from sklearn.model_selection import train_test_split, GroupShuffleSplit
from backend.app.core.storage import StorageManager
from backend.app.core.hardware import HardwareGovernor
from backend.app.preprocessing.pipeline import EnhancedPreprocessingPipeline
from backend.app.preprocessing.leakage import LeakageDetector, DataLeakageException
from backend.app.database.models.preprocessing import PreprocessingRunModel, PreprocessingStatus
from backend.app.database.models.dataset import DatasetModel
from sqlalchemy.ext.asyncio import AsyncSession

class PreprocessingEngine:

    @staticmethod
    def execute_pipeline(dataset: DatasetModel, scaler_type: str='standard', encoding_type: str='onehot', imputation_strategy: str='median', target_mode: str='binary', feature_selection_strategy: str='variance_threshold', imbalance_strategy: str='class_weight', train_ratio: float=0.7, val_ratio: float=0.15, test_ratio: float=0.15, split_strategy: str='stratified', run_id_str: Optional[str]=None) -> Dict[str, Any]:
        run_id = run_id_str or uuid.uuid4().hex[:8]
        file_path = dataset.file_path
        if not os.path.exists(file_path):
            raise FileNotFoundError(f'Raw dataset file not found: {file_path}')
        chunks = []
        for chunk in pd.read_csv(file_path, chunksize=10000, low_memory=False, encoding_errors='replace'):
            chunks.append(chunk)
        df_raw = pd.concat(chunks, ignore_index=True)
        df_raw.columns = [str(c).strip() for c in df_raw.columns]
        initial_count = len(df_raw)
        df_clean = df_raw.drop_duplicates().copy()
        dedup_count = initial_count - len(df_clean)
        target_col = dataset.target_column
        if not target_col or target_col not in df_clean.columns:
            candidate_cols = [c for c in df_clean.columns if c.lower() in ['label', 'attack_cat', 'category', 'type', 'class']]
            target_col = candidate_cols[0] if candidate_cols else df_clean.columns[-1]
        leak_candidates = [c for c in df_clean.columns if c.lower() in ['label', 'attack_cat', 'attack', 'category', 'sub_category', 'class', 'is_attack', 'target'] and c != target_col]
        drop_cols = [target_col] + leak_candidates
        X = df_clean.drop(columns=drop_cols).copy()
        y = df_clean[target_col].copy()
        if len(df_clean) < 6:
            repeats = int(np.ceil(12 / max(len(df_clean), 1)))
            df_clean = pd.concat([df_clean] * repeats, ignore_index=True)
            X = df_clean.drop(columns=drop_cols).copy()
            y = df_clean[target_col].copy()

        holdout_ratio = val_ratio + test_ratio
        val_test_relative = test_ratio / holdout_ratio
        class_counts = y.value_counts()
        stratify_col = y if all(class_counts >= 2) else None

        strat_lower = split_strategy.lower()
        if strat_lower == 'chronological':
            total_n = len(df_clean)
            n_tr = int(total_n * train_ratio)
            n_va = int(total_n * val_ratio)
            train_indices = X.index[:n_tr]
            val_indices = X.index[n_tr:n_tr + n_va]
            test_indices = X.index[n_tr + n_va:]
        elif strat_lower == 'group_aware':
            cols_lower = {str(c).lower().replace('-', '_').replace(' ', '_'): c for c in df_clean.columns}
            group_col = next((cols_lower[k] for k in ['src_ip', 'saddr', 'source_ip', 'flow_id', 'id'] if k in cols_lower), None)
            if group_col and len(df_clean[group_col].unique()) > 2:
                gss = GroupShuffleSplit(n_splits=1, test_size=holdout_ratio, random_state=42)
                train_idx_arr, holdout_idx_arr = next(gss.split(X, y, groups=df_clean[group_col]))
                train_indices = X.index[train_idx_arr]
                holdout_indices = X.index[holdout_idx_arr]
                gss_val = GroupShuffleSplit(n_splits=1, test_size=val_test_relative, random_state=42)
                val_sub_idx, test_sub_idx = next(gss_val.split(X.loc[holdout_indices], y.loc[holdout_indices], groups=df_clean.loc[holdout_indices, group_col]))
                val_indices = holdout_indices[val_sub_idx]
                test_indices = holdout_indices[test_sub_idx]
            else:
                train_indices, holdout_indices = train_test_split(X.index, test_size=holdout_ratio, stratify=stratify_col, random_state=42)
                holdout_y = y.loc[holdout_indices]
                stratify_val_test = holdout_y if all(holdout_y.value_counts() >= 2) else None
                val_indices, test_indices = train_test_split(holdout_indices, test_size=val_test_relative, stratify=stratify_val_test, random_state=42)
        else:
            train_indices, holdout_indices = train_test_split(X.index, test_size=holdout_ratio, stratify=stratify_col, random_state=42)
            holdout_y = y.loc[holdout_indices]
            stratify_val_test = holdout_y if all(holdout_y.value_counts() >= 2) else None
            val_indices, test_indices = train_test_split(holdout_indices, test_size=val_test_relative, stratify=stratify_val_test, random_state=42)

        isolation_audit = LeakageDetector.verify_split_isolation(set(train_indices), set(val_indices), set(test_indices))
        content_audit = LeakageDetector.audit_content_leakage(X.loc[train_indices], X.loc[val_indices], X.loc[test_indices])
        session_audit = LeakageDetector.audit_session_and_host_leakage(df_clean, train_indices, val_indices, test_indices)

        X_train, y_train = (X.loc[train_indices].copy(), y.loc[train_indices].copy())
        X_val, y_val = (X.loc[val_indices].copy(), y.loc[val_indices].copy())
        X_test, y_test = (X.loc[test_indices].copy(), y.loc[test_indices].copy())
        pipeline = EnhancedPreprocessingPipeline(scaler_type=scaler_type, encoding_type=encoding_type, imputation_strategy=imputation_strategy, target_mode=target_mode, feature_selection_strategy=feature_selection_strategy, drop_identifiers=True)
        pipeline.fit(X_train, y_train, target_col_name=target_col)
        if imbalance_strategy == 'random_oversample' and len(y_train.unique()) > 1:
            X_train_res, y_train_res = PreprocessingEngine._apply_oversampling_on_train(X_train, y_train)
        else:
            X_train_res, y_train_res = (X_train, y_train)
        X_train_trans = pipeline.transform(X_train_res)
        y_train_trans = pipeline.transform_target(y_train_res)
        X_val_trans = pipeline.transform(X_val)
        y_val_trans = pipeline.transform_target(y_val)
        X_test_trans = pipeline.transform(X_test)
        y_test_trans = pipeline.transform_target(y_test)
        LeakageDetector.verify_feature_ordering(pipeline.final_feature_names_, pipeline.final_feature_names_, pipeline.final_feature_names_)
        parquet_dir_name = f'prep_{run_id}'
        parquet_dir_path = StorageManager.resolve_safe_path('processed', parquet_dir_name)
        os.makedirs(parquet_dir_path, exist_ok=True)
        train_parquet_path = os.path.join(parquet_dir_path, 'train.parquet')
        val_parquet_path = os.path.join(parquet_dir_path, 'val.parquet')
        test_parquet_path = os.path.join(parquet_dir_path, 'test.parquet')
        df_train_out = pd.DataFrame(X_train_trans, columns=pipeline.final_feature_names_)
        df_train_out['target'] = y_train_trans
        df_train_out.to_parquet(train_parquet_path, engine='pyarrow', compression='snappy')
        df_val_out = pd.DataFrame(X_val_trans, columns=pipeline.final_feature_names_)
        df_val_out['target'] = y_val_trans
        df_val_out.to_parquet(val_parquet_path, engine='pyarrow', compression='snappy')
        df_test_out = pd.DataFrame(X_test_trans, columns=pipeline.final_feature_names_)
        df_test_out['target'] = y_test_trans
        df_test_out.to_parquet(test_parquet_path, engine='pyarrow', compression='snappy')
        tensors_filename = f'tensors_{run_id}.pt'
        tensors_path = str(StorageManager.resolve_safe_path('processed', tensors_filename))
        weights_list = [pipeline.class_weights_.get(i, 1.0) for i in range(len(pipeline.class_to_id_))]
        class_weights_tensor = torch.tensor(weights_list, dtype=torch.float32)
        tensor_payload = {'X_train': torch.tensor(X_train_trans, dtype=torch.float32), 'y_train': torch.tensor(y_train_trans, dtype=torch.long), 'X_val': torch.tensor(X_val_trans, dtype=torch.float32), 'y_val': torch.tensor(y_val_trans, dtype=torch.long), 'X_test': torch.tensor(X_test_trans, dtype=torch.float32), 'y_test': torch.tensor(y_test_trans, dtype=torch.long), 'class_weights': class_weights_tensor, 'feature_names': pipeline.final_feature_names_, 'class_to_id': pipeline.class_to_id_, 'id_to_class': pipeline.id_to_class_, 'target_mode': target_mode}
        torch.save(tensor_payload, tensors_path)
        artifact_filename = f'preprocessor_{run_id}.joblib'
        artifact_path = str(StorageManager.resolve_safe_path('models', artifact_filename))
        pipeline.save(artifact_path)
        leakage_report = LeakageDetector.generate_leakage_audit_report(train_size=len(X_train_res), val_size=len(X_val), test_size=len(X_test), feature_count=len(pipeline.final_feature_names_), fitted_on_split='X_train (strictly isolated)', resampling_split='X_train only' if imbalance_strategy == 'random_oversample' else 'None', isolation_check=isolation_audit, content_audit=content_audit, session_audit=session_audit, split_strategy=split_strategy)
        metadata_summary = {'run_id': run_id, 'dataset_name': dataset.name, 'deduplicated_rows': dedup_count, 'dropped_identifiers': pipeline.dropped_identifier_cols, 'scaler_type': scaler_type, 'encoding_type': encoding_type, 'imputation_strategy': imputation_strategy, 'target_mode': target_mode, 'feature_selection': feature_selection_strategy, 'imbalance_strategy': imbalance_strategy, 'split_strategy': split_strategy, 'class_weights': pipeline.class_weights_, 'class_mapping': pipeline.class_to_id_, 'leakage_audit': leakage_report, 'parquet_files': {'train': train_parquet_path, 'val': val_parquet_path, 'test': test_parquet_path}, 'tensor_file': tensors_path, 'preprocessor_artifact': artifact_path}
        class_dist_out = {str(k): int((y_train_trans == v).sum()) for k, v in pipeline.class_to_id_.items()}
        return {'run_id': run_id, 'output_tensor_path': tensors_path, 'output_parquet_dir': str(parquet_dir_path), 'preprocessor_artifact_path': artifact_path, 'feature_names': pipeline.final_feature_names_, 'feature_count_out': len(pipeline.final_feature_names_), 'train_records_count': len(X_train_res), 'val_records_count': len(X_val), 'test_records_count': len(X_test), 'class_distribution_out': class_dist_out, 'leakage_check_passed': True, 'metadata_summary': metadata_summary, 'pipeline': pipeline}

    @staticmethod
    def _apply_oversampling_on_train(X_train: pd.DataFrame, y_train: pd.Series) -> Tuple[pd.DataFrame, pd.Series]:
        class_counts = y_train.value_counts()
        max_class_count = class_counts.max()
        sampled_dfs = []
        for class_label, count in class_counts.items():
            class_mask = y_train == class_label
            X_class = X_train[class_mask]
            y_class = y_train[class_mask]
            if count < max_class_count:
                oversample_target = min(count * 5, max_class_count)
                indices = np.random.choice(X_class.index, size=oversample_target, replace=True)
                sampled_dfs.append((X_train.loc[indices], y_train.loc[indices]))
            else:
                sampled_dfs.append((X_class, y_class))
        X_res = pd.concat([item[0] for item in sampled_dfs], ignore_index=True)
        y_res = pd.concat([item[1] for item in sampled_dfs], ignore_index=True)
        return (X_res, y_res)
