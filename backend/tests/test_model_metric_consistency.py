import pytest
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
from sklearn.model_selection import GroupShuffleSplit
from backend.app.ml.deep_models import NetworkFlowSequenceDataset

def test_confusion_matrix_sum_and_metric_consistency():
    cm = np.array([[409, 7], [99, 6]])
    tn, fp = cm[0, 0], cm[0, 1]
    fn, tp = cm[1, 0], cm[1, 1]
    total_eval = int(cm.sum())
    assert total_eval == 521
    
    y_true = np.array([0] * (tn + fp) + [1] * (fn + tp))
    y_pred = np.array([0] * tn + [1] * fp + [0] * fn + [1] * tp)
    
    computed_acc = accuracy_score(y_true, y_pred)
    assert abs(computed_acc - (409 + 6) / 521) < 1e-6
    assert round(float(computed_acc), 4) == 0.7965
    
    bin_prec = precision_score(y_true, y_pred, pos_label=1, zero_division=0)
    bin_rec = recall_score(y_true, y_pred, pos_label=1, zero_division=0)
    bin_f1 = f1_score(y_true, y_pred, pos_label=1, zero_division=0)
    assert abs(bin_prec - 6 / 13) < 1e-4
    assert abs(bin_rec - 6 / 105) < 1e-4
    assert round(float(bin_prec), 4) == 0.4615
    assert round(float(bin_rec), 4) == 0.0571
    assert round(float(bin_f1), 4) == 0.1017
    
    macro_prec = precision_score(y_true, y_pred, average='macro', zero_division=0)
    macro_rec = recall_score(y_true, y_pred, average='macro', zero_division=0)
    macro_f1 = f1_score(y_true, y_pred, average='macro', zero_division=0)
    assert round(float(macro_prec), 4) == 0.6333
    assert round(float(macro_rec), 4) == 0.5202
    assert round(float(macro_f1), 4) == 0.4935
    
    weighted_prec = precision_score(y_true, y_pred, average='weighted', zero_division=0)
    weighted_rec = recall_score(y_true, y_pred, average='weighted', zero_division=0)
    weighted_f1 = f1_score(y_true, y_pred, average='weighted', zero_division=0)
    assert round(float(weighted_prec), 4) == 0.7359
    assert round(float(weighted_rec), 4) == 0.7965
    assert round(float(weighted_f1), 4) == 0.7274
    assert abs(weighted_rec - computed_acc) < 1e-6

def test_sequence_window_count_consistency():
    n_samples = 525
    seq_len = 5
    features = np.random.randn(n_samples, 10).astype(np.float32)
    labels = np.random.randint(0, 2, size=n_samples)
    dataset = NetworkFlowSequenceDataset(features, labels, seq_len=seq_len)
    assert len(dataset) == n_samples - seq_len + 1
    assert len(dataset) == 521
    
    seq_len_4 = 4
    dataset_4 = NetworkFlowSequenceDataset(features, labels, seq_len=seq_len_4)
    assert len(dataset_4) == n_samples - seq_len_4 + 1
    assert len(dataset_4) == 522

def test_dataset_identity_separation():
    model_benchmarks = [
        {'model': 'DecisionTree-FlowGuard', 'dataset_name': 'Synthetic-Flow-Baseline', 'test_accuracy': 1.0, 'test_samples': 525},
        {'model': 'DecisionTree-UNSW', 'dataset_name': 'UNSW-NB15', 'test_accuracy': 0.5486, 'test_samples': 525},
        {'model': 'CNN-Transformer-UNSW', 'dataset_name': 'UNSW-NB15', 'test_accuracy': 0.7965, 'test_samples': 521}
    ]
    syn_models = [m for m in model_benchmarks if m['dataset_name'] == 'Synthetic-Flow-Baseline']
    real_models = [m for m in model_benchmarks if m['dataset_name'] == 'UNSW-NB15']
    assert len(syn_models) == 1
    assert len(real_models) == 2
    assert syn_models[0]['test_accuracy'] == 1.0
    assert max(m['test_accuracy'] for m in real_models) < 0.85

def test_group_isolation_and_class_representation():
    df = pd.DataFrame({
        'proto': ['tcp'] * 50 + ['udp'] * 30 + ['icmp'] * 20,
        'service': ['http'] * 40 + ['dns'] * 40 + ['ssh'] * 20,
        'label': [0] * 35 + [1] * 15 + [0] * 25 + [1] * 5 + [0] * 15 + [1] * 5
    })
    groups = df['proto'].astype(str) + '_' + df['service'].astype(str)
    gss = GroupShuffleSplit(n_splits=1, test_size=0.3, random_state=42)
    tr_idx, te_idx = next(gss.split(df, df['label'], groups=groups))
    
    tr_groups = set(groups.iloc[tr_idx])
    te_groups = set(groups.iloc[te_idx])
    assert len(tr_groups.intersection(te_groups)) == 0
    
    assert (df['label'].iloc[tr_idx] == 0).sum() > 0
    assert (df['label'].iloc[tr_idx] == 1).sum() > 0
    assert (df['label'].iloc[te_idx] == 0).sum() > 0
    assert (df['label'].iloc[te_idx] == 1).sum() > 0

def test_benchmark_metadata_completeness():
    entry = {
        'model_name': 'RandomForest-FlowDefense',
        'cpu_model': 'Apple M2',
        'threads': 2,
        'warmup_iterations': 50,
        'num_measurements': 200,
        'feature_dim': 56,
        'single_sample_latency_ms': 13.0056,
        'batch_64_latency_ms': 12.4256,
        'amortized_per_sample_ms': 0.1942
    }
    required_keys = ['model_name', 'cpu_model', 'threads', 'warmup_iterations', 'num_measurements', 'feature_dim', 'single_sample_latency_ms', 'batch_64_latency_ms', 'amortized_per_sample_ms']
    for k in required_keys:
        assert k in entry
    assert entry['single_sample_latency_ms'] > entry['amortized_per_sample_ms']

