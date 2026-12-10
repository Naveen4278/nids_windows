import os
import time
import uuid
import hashlib
import threading
import datetime
from pathlib import Path
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union
import joblib
import numpy as np
import pandas as pd
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.model_selection import StratifiedKFold, GridSearchCV
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix, classification_report
from backend.app.config import settings
from backend.app.core.storage import StorageManager
from backend.app.core.hardware import HardwareGovernor
from backend.app.logging_config import logger
from backend.app.exceptions import NIDSException

class MLAlgorithm(str, Enum):
    DECISION_TREE = 'decision_tree'
    RANDOM_FOREST = 'random_forest'
    GRADIENT_BOOSTING = 'gradient_boosting'
    MLP = 'mlp'
ALGORITHM_CONFIGS: Dict[str, Dict[str, Any]] = {MLAlgorithm.DECISION_TREE.value: {'name': 'Decision Tree Classifier', 'description': 'Fast single-estimator tree optimized for interpretable rule extraction and line-rate flow inspection.', 'default_params': {'criterion': 'gini', 'max_depth': 12, 'min_samples_split': 5, 'min_samples_leaf': 2, 'class_weight': 'balanced', 'random_state': 42}, 'param_grid': {'criterion': ['gini', 'entropy'], 'max_depth': [8, 12, 16], 'min_samples_split': [2, 5, 10]}}, MLAlgorithm.RANDOM_FOREST.value: {'name': 'Random Forest Classifier', 'description': 'Ensemble of bagging decision trees with feature sub-sampling for robust non-linear anomaly detection.', 'default_params': {'n_estimators': 100, 'max_depth': 15, 'min_samples_split': 4, 'min_samples_leaf': 2, 'class_weight': 'balanced', 'n_jobs': 2, 'random_state': 42}, 'param_grid': {'n_estimators': [50, 100], 'max_depth': [10, 15, 20], 'min_samples_split': [2, 4]}}, MLAlgorithm.GRADIENT_BOOSTING.value: {'name': 'Histogram Gradient Boosting', 'description': 'Modern histogram-based gradient boosting optimized for large tabular flows with native early stopping.', 'default_params': {'learning_rate': 0.1, 'max_iter': 100, 'max_depth': 8, 'min_samples_leaf': 20, 'class_weight': 'balanced', 'random_state': 42}, 'param_grid': {'learning_rate': [0.05, 0.1, 0.2], 'max_iter': [50, 100], 'max_depth': [6, 8, 12]}}, MLAlgorithm.MLP.value: {'name': 'Multi-Layer Perceptron (MLP)', 'description': 'Feed-forward neural network with backpropagation and adaptive regularization for tabular patterns.', 'default_params': {'hidden_layer_sizes': (64, 32), 'activation': 'relu', 'alpha': 0.0001, 'learning_rate_init': 0.001, 'max_iter': 150, 'early_stopping': True, 'random_state': 42}, 'param_grid': {'hidden_layer_sizes': [(64, 32), (128, 64), (64,)], 'alpha': [0.0001, 0.001], 'activation': ['relu', 'tanh']}}}
_TRAINING_CONCURRENCY_LOCK = threading.Lock()

class ClassicalMLEngine:

    @classmethod
    def get_supported_algorithms(cls) -> Dict[str, Dict[str, Any]]:
        return ALGORITHM_CONFIGS

    @classmethod
    def create_classifier(cls, algorithm: str, custom_params: Optional[Dict[str, Any]]=None):
        algo_key = algorithm.lower().replace('-', '_').replace(' ', '_')
        if algo_key not in ALGORITHM_CONFIGS:
            raise ValueError(f"Unsupported algorithm '{algorithm}'. Supported: {list(ALGORITHM_CONFIGS.keys())}")
        params = ALGORITHM_CONFIGS[algo_key]['default_params'].copy()
        if custom_params:
            for k, v in custom_params.items():
                if v is not None:
                    params[k] = v
        if algo_key == MLAlgorithm.DECISION_TREE.value:
            return DecisionTreeClassifier(**params)
        elif algo_key == MLAlgorithm.RANDOM_FOREST.value:
            return RandomForestClassifier(**params)
        elif algo_key == MLAlgorithm.GRADIENT_BOOSTING.value:
            return HistGradientBoostingClassifier(**params)
        elif algo_key == MLAlgorithm.MLP.value:
            if 'hidden_layer_sizes' in params and isinstance(params['hidden_layer_sizes'], list):
                params['hidden_layer_sizes'] = tuple(params['hidden_layer_sizes'])
            return MLPClassifier(**params)
        else:
            raise ValueError(f'Unknown classifier mapping: {algo_key}')

    @classmethod
    def load_preprocessed_partitions(cls, parquet_dir: Optional[str]=None, tensor_path: Optional[str]=None) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series, Optional[pd.DataFrame], Optional[pd.Series], Dict[str, Any]]:
        metadata: Dict[str, Any] = {'feature_names': [], 'class_to_id': {}, 'id_to_class': {}, 'target_mode': 'binary'}
        if parquet_dir and os.path.isdir(parquet_dir):
            train_p = os.path.join(parquet_dir, 'train.parquet')
            test_p = os.path.join(parquet_dir, 'test.parquet')
            val_p = os.path.join(parquet_dir, 'val.parquet')
            if not os.path.isfile(train_p) or not os.path.isfile(test_p):
                raise FileNotFoundError(f'Missing train.parquet or test.parquet in {parquet_dir}')
            df_train = pd.read_parquet(train_p)
            df_test = pd.read_parquet(test_p)
            df_val = pd.read_parquet(val_p) if os.path.isfile(val_p) else None
            if 'target' not in df_train.columns or 'target' not in df_test.columns:
                raise ValueError("Partitions missing 'target' label column")
            y_train = df_train['target']
            X_train = df_train.drop(columns=['target'])
            y_test = df_test['target']
            X_test = df_test.drop(columns=['target'])
            if df_val is not None and 'target' in df_val.columns:
                y_val = df_val['target']
                X_val = df_val.drop(columns=['target'])
            else:
                X_val, y_val = (None, None)
            if list(X_train.columns) != list(X_test.columns):
                raise ValueError('X_train and X_test have discordant feature schemas!')
            metadata['feature_names'] = list(X_train.columns)
            unique_classes = sorted(list(set(y_train.unique()) | set(y_test.unique())))
            metadata['target_mode'] = 'binary' if len(unique_classes) <= 2 else 'multiclass'
            metadata['class_to_id'] = {str(c): int(c) for c in unique_classes}
            metadata['id_to_class'] = {int(c): str(c) for c in unique_classes}
            return (X_train, y_train, X_test, y_test, X_val, y_val, metadata)
        elif tensor_path and os.path.isfile(tensor_path):
            import torch
            tensors = torch.load(tensor_path, map_location='cpu')
            feature_names = tensors.get('feature_names', [f'feat_{i}' for i in range(tensors['X_train'].shape[1])])
            X_train = pd.DataFrame(tensors['X_train'].numpy(), columns=feature_names)
            y_train = pd.Series(tensors['y_train'].numpy(), name='target')
            X_test = pd.DataFrame(tensors['X_test'].numpy(), columns=feature_names)
            y_test = pd.Series(tensors['y_test'].numpy(), name='target')
            if 'X_val' in tensors and 'y_val' in tensors:
                X_val = pd.DataFrame(tensors['X_val'].numpy(), columns=feature_names)
                y_val = pd.Series(tensors['y_val'].numpy(), name='target')
            else:
                X_val, y_val = (None, None)
            metadata['feature_names'] = feature_names
            metadata['class_to_id'] = tensors.get('class_to_id', {})
            metadata['id_to_class'] = tensors.get('id_to_class', {})
            metadata['target_mode'] = tensors.get('target_mode', 'binary')
            return (X_train, y_train, X_test, y_test, X_val, y_val, metadata)
        else:
            raise FileNotFoundError(f"No valid preprocessed partitions found at parquet='{parquet_dir}' or tensor='{tensor_path}'")

    @classmethod
    def train_and_evaluate(cls, algorithm: str, X_train: pd.DataFrame, y_train: pd.Series, X_test: pd.DataFrame, y_test: pd.Series, metadata: Optional[Dict[str, Any]]=None, tune_hyperparameters: bool=False, custom_hyperparameters: Optional[Dict[str, Any]]=None, cv_folds: int=3, model_name: Optional[str]=None, version_string: str='v1.0.0', preprocessor_run_id: Optional[str]=None, stage_callback: Optional[Any]=None) -> Dict[str, Any]:
        algo_key = algorithm.lower().replace('-', '_').replace(' ', '_')
        if algo_key not in ALGORITHM_CONFIGS:
            raise ValueError(f'Unknown algorithm: {algorithm}')
        meta = metadata or {}
        feature_names = meta.get('feature_names', list(X_train.columns))
        class_to_id = meta.get('class_to_id', {})
        id_to_class = meta.get('id_to_class', {})
        target_mode = meta.get('target_mode', 'binary')
        logger.info(f'Acquiring ML training concurrency lock for {algo_key}...')
        with _TRAINING_CONCURRENCY_LOCK:
            logger.info(f'Lock acquired. Running pre-flight hardware safety check...')
            HardwareGovernor.ensure_resources_for_job(estimated_ram_gb=1.2, estimated_disk_gb=0.2)
            if stage_callback:
                stage_callback(10.0, f"Initializing {ALGORITHM_CONFIGS[algo_key]['name']}")
            if list(X_train.columns) != list(X_test.columns):
                raise ValueError('Feature mismatch between training and test sets')
            base_estimator = cls.create_classifier(algo_key, custom_hyperparameters)
            chosen_params = custom_hyperparameters or ALGORITHM_CONFIGS[algo_key]['default_params'].copy()
            best_cv_score = None
            t_start = time.perf_counter()
            if tune_hyperparameters:
                if stage_callback:
                    stage_callback(25.0, f'Running {cv_folds}-Fold Stratified Hyperparameter Optimization')
                param_grid = ALGORITHM_CONFIGS[algo_key]['param_grid']
                cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=42)
                grid_search = GridSearchCV(estimator=base_estimator, param_grid=param_grid, cv=cv, scoring='f1_weighted', n_jobs=2, refit=True)
                logger.info(f'Starting GridSearchCV on X_train (shape {X_train.shape})...')
                grid_search.fit(X_train, y_train)
                fitted_model = grid_search.best_estimator_
                chosen_params = grid_search.best_params_
                best_cv_score = round(float(grid_search.best_score_), 4)
                logger.info(f'Grid search complete. Best params: {chosen_params}, CV F1: {best_cv_score}')
            else:
                if stage_callback:
                    stage_callback(30.0, f"Fitting {ALGORITHM_CONFIGS[algo_key]['name']} on {len(X_train)} samples")
                logger.info(f'Fitting {algo_key} estimator on {X_train.shape} samples...')
                base_estimator.fit(X_train, y_train)
                fitted_model = base_estimator
            t_train_end = time.perf_counter()
            training_time_seconds = round(t_train_end - t_start, 4)
            if stage_callback:
                stage_callback(70.0, 'Benchmarking inference latency on held-out test split')
            bench_sample_size = min(100, len(X_test))
            sample_slice = X_test.iloc[:bench_sample_size] if hasattr(X_test, 'iloc') else X_test[:bench_sample_size]
            single_sample = sample_slice.iloc[:1] if hasattr(sample_slice, 'iloc') else sample_slice[:1]
            for _ in range(20):
                _ = fitted_model.predict(single_sample)
            single_latencies = []
            for _ in range(50):
                t0 = time.perf_counter_ns()
                _ = fitted_model.predict(single_sample)
                t1 = time.perf_counter_ns()
                single_latencies.append((t1 - t0) / 1000000.0)
            latency_ms = round(float(np.mean(single_latencies)), 4)
            if stage_callback:
                stage_callback(80.0, 'Calculating comprehensive test metrics & confusion matrix')
            y_pred = fitted_model.predict(X_test)
            y_pred_proba = None
            if hasattr(fitted_model, 'predict_proba'):
                try:
                    y_pred_proba = fitted_model.predict_proba(X_test)
                except Exception as e:
                    logger.warning(f'predict_proba unavailable: {e}')
            acc = round(float(accuracy_score(y_test, y_pred)), 4)
            prec = round(float(precision_score(y_test, y_pred, average='weighted', zero_division=0)), 4)
            rec = round(float(recall_score(y_test, y_pred, average='weighted', zero_division=0)), 4)
            f1 = round(float(f1_score(y_test, y_pred, average='weighted', zero_division=0)), 4)
            macro_f1 = round(float(f1_score(y_test, y_pred, average='macro', zero_division=0)), 4)
            weighted_f1 = round(float(f1_score(y_test, y_pred, average='weighted', zero_division=0)), 4)
            conf_mat = confusion_matrix(y_test, y_pred).tolist()
            per_class = classification_report(y_test, y_pred, output_dict=True, zero_division=0)
            auc_roc = None
            if y_pred_proba is not None:
                try:
                    n_classes = len(np.unique(y_test))
                    if n_classes == 2 and y_pred_proba.shape[1] >= 2:
                        auc_roc = round(float(roc_auc_score(y_test, y_pred_proba[:, 1])), 4)
                    elif n_classes > 2 and y_pred_proba.shape[1] == n_classes:
                        auc_roc = round(float(roc_auc_score(y_test, y_pred_proba, multi_class='ovr', average='weighted')), 4)
                except Exception as auc_err:
                    logger.warning(f'Could not compute ROC-AUC: {auc_err}')
                    auc_roc = None
            if stage_callback:
                stage_callback(90.0, 'Serializing model bundle and calculating SHA-256 checksum')
            model_id_str = str(uuid.uuid4())[:8]
            clean_name = (model_name or f'{algo_key}_{model_id_str}').lower().replace(' ', '_')
            artifact_filename = f'{clean_name}_{version_string}.joblib'
            artifact_path = str(StorageManager.resolve_safe_path('models', artifact_filename))
            bundle: Dict[str, Any] = {'estimator': fitted_model, 'algorithm': algo_key, 'hyperparameters': chosen_params, 'feature_names': feature_names, 'class_to_id': class_to_id, 'id_to_class': id_to_class, 'target_mode': target_mode, 'metrics': {'accuracy': acc, 'precision': prec, 'recall': rec, 'f1_score': f1, 'macro_f1': macro_f1, 'weighted_f1': weighted_f1, 'auc_roc': auc_roc, 'latency_ms': latency_ms, 'training_time_seconds': training_time_seconds, 'best_cv_score': best_cv_score}, 'confusion_matrix': conf_mat, 'per_class_metrics': per_class, 'preprocessor_run_id': str(preprocessor_run_id) if preprocessor_run_id else None, 'created_at': datetime.datetime.utcnow().isoformat()}
            joblib.dump(bundle, artifact_path, compress=3)
            hasher = hashlib.sha256()
            with open(artifact_path, 'rb') as f:
                while (chunk := f.read(65536)):
                    hasher.update(chunk)
            sha256_checksum = hasher.hexdigest()
            file_size_mb = round(os.path.getsize(artifact_path) / (1024 * 1024), 3)
            if stage_callback:
                stage_callback(95.0, 'Verifying saved artifact reload and inference output consistency')
            logger.info(f'Reloading {artifact_path} to verify serialization integrity...')
            reloaded_bundle = joblib.load(artifact_path)
            reloaded_model = reloaded_bundle['estimator']
            verify_slice = X_test.iloc[:10] if hasattr(X_test, 'iloc') else X_test[:10]
            orig_preds = fitted_model.predict(verify_slice)
            reloaded_preds = reloaded_model.predict(verify_slice)
            if not np.array_equal(orig_preds, reloaded_preds):
                raise ValueError('Model reload verification FAILED: predictions differ after serialization!')
            logger.info('Artifact reload verified: identical inference output confirmed.')
            if stage_callback:
                stage_callback(100.0, 'Training and verification complete')
            return {'model_name': model_name or f"{ALGORITHM_CONFIGS[algo_key]['name']} {version_string}", 'algorithm': algo_key, 'architecture': ALGORITHM_CONFIGS[algo_key]['name'], 'framework': 'scikit-learn', 'version_string': version_string, 'artifact_path': artifact_path, 'sha256_checksum': sha256_checksum, 'file_size_mb': file_size_mb, 'hyperparameters': chosen_params, 'best_cv_score': best_cv_score, 'training_time_seconds': training_time_seconds, 'accuracy': acc, 'precision': prec, 'recall': rec, 'f1_score': f1, 'macro_f1': macro_f1, 'weighted_f1': weighted_f1, 'auc_roc': auc_roc, 'latency_ms': latency_ms, 'confusion_matrix': conf_mat, 'per_class_metrics': per_class, 'verified': True, 'features_count': len(feature_names), 'train_records_count': len(X_train), 'test_records_count': len(X_test)}

    @classmethod
    def predict_flow(cls, model_artifact_path: str, input_data: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame, np.ndarray], preprocessor_artifact_path: Optional[str]=None) -> Dict[str, Any]:
        if not os.path.isfile(model_artifact_path):
            raise FileNotFoundError(f'Model artifact not found at {model_artifact_path}')
        bundle = joblib.load(model_artifact_path)
        estimator = bundle['estimator']
        expected_features = bundle.get('feature_names', [])
        id_to_class = bundle.get('id_to_class', {})
        if isinstance(input_data, dict):
            input_df = pd.DataFrame([input_data])
        elif isinstance(input_data, list):
            input_df = pd.DataFrame(input_data)
        elif isinstance(input_data, pd.DataFrame):
            input_df = input_data.copy()
        elif isinstance(input_data, np.ndarray):
            input_df = pd.DataFrame(input_data, columns=expected_features[:input_data.shape[1]])
        else:
            raise ValueError(f'Unsupported input data type: {type(input_data)}')
        if preprocessor_artifact_path and os.path.isfile(preprocessor_artifact_path):
            preprocessor = joblib.load(preprocessor_artifact_path)
            X_infer, _ = preprocessor.transform(input_df)
        else:
            missing_cols = [c for c in expected_features if c not in input_df.columns]
            for col in missing_cols:
                input_df[col] = 0.0
            X_infer = input_df[expected_features]
        preds = estimator.predict(X_infer)
        probabilities = None
        if hasattr(estimator, 'predict_proba'):
            try:
                probabilities = estimator.predict_proba(X_infer).tolist()
            except Exception:
                probabilities = None
        predictions_list = []
        for i, pred_id in enumerate(preds):
            pred_id_int = int(pred_id)
            class_name = id_to_class.get(pred_id_int, str(pred_id_int))
            probs = probabilities[i] if probabilities is not None else None
            predictions_list.append({'predicted_id': pred_id_int, 'predicted_label': class_name, 'is_attack': pred_id_int != 0, 'confidence_scores': probs})
        return {'total_samples': len(predictions_list), 'predictions': predictions_list, 'model_algorithm': bundle.get('algorithm'), 'model_latency_ms': bundle.get('metrics', {}).get('latency_ms', 1.0)}
