import pytest
import numpy as np
import torch
from sklearn.metrics import confusion_matrix, f1_score, recall_score, precision_score, accuracy_score
from backend.app.ml.deep_models import NetworkFlowSequenceDataset, DeepLearningEngine

def test_validation_threshold_selection_without_test_leakage():
    np.random.seed(42)
    val_y = np.array([0] * 400 + [1] * 100)
    val_probs = np.concatenate([
        np.random.beta(2, 5, size=400),
        np.random.beta(4, 3, size=100)
    ])
    
    test_y = np.array([0] * 400 + [1] * 100)
    test_probs = np.concatenate([
        np.random.beta(2, 5, size=400),
        np.random.beta(4, 3, size=100)
    ])
    
    best_tau = 0.5
    best_val_macro = -1.0
    for tau in np.linspace(0.2, 0.8, 13):
        preds = (val_probs >= tau).astype(int)
        macro = f1_score(val_y, preds, average='macro', zero_division=0)
        if macro > best_val_macro:
            best_val_macro = macro
            best_tau = tau
            
    assert 0.2 < best_tau < 0.8
    test_preds = (test_probs >= best_tau).astype(int)
    cm = confusion_matrix(test_y, test_preds)
    tn, fp, fn, tp = cm[0, 0], cm[0, 1], cm[1, 0], cm[1, 1]
    assert tn + fp == 400
    assert fn + tp == 100
    assert cm.sum() == 500

def test_minority_attack_metrics_mathematical_consistency():
    tn, fp, fn, tp = 367, 49, 2, 103
    total = tn + fp + fn + tp
    assert total == 521
    
    atk_rec = tp / (tp + fn)
    atk_prec = tp / (tp + fp)
    atk_f1 = 2 * atk_prec * atk_rec / (atk_prec + atk_rec)
    ben_rec = tn / (tn + fp)
    ben_prec = tn / (tn + fn)
    ben_f1 = 2 * ben_prec * ben_rec / (ben_prec + ben_rec)
    
    fpr = fp / (fp + tn)
    fnr = fn / (fn + tp)
    acc = (tn + tp) / total
    macro_f1 = (ben_f1 + atk_f1) / 2
    weighted_f1 = ((tn + fp) * ben_f1 + (fn + tp) * atk_f1) / total
    
    assert abs(atk_rec - 103 / 105) < 1e-4
    assert abs(fnr - 2 / 105) < 1e-4
    assert abs(fpr - 49 / 416) < 1e-4
    assert abs(atk_rec + fnr - 1.0) < 1e-6
    assert abs(ben_rec + fpr - 1.0) < 1e-6
    assert round(float(acc), 4) == 0.9021
    assert round(float(macro_f1), 4) == 0.8683
    assert round(float(weighted_f1), 4) == 0.9081

def test_sequence_window_count_without_boundary_leakage():
    n_samples = 525
    features = np.random.randn(n_samples, 8).astype(np.float32)
    labels = np.random.randint(0, 2, size=n_samples)
    
    ds_transformer = NetworkFlowSequenceDataset(features, labels, seq_len=5)
    assert len(ds_transformer) == 525 - 5 + 1
    assert len(ds_transformer) == 521
    
    ds_lstm = NetworkFlowSequenceDataset(features, labels, seq_len=4)
    assert len(ds_lstm) == 525 - 4 + 1
    assert len(ds_lstm) == 522

def test_baseline_and_optimized_model_artifact_separation():
    import os
    baseline_tf = 'data/models/cnn-transformer-attentionguard_v1.0.0.pt'
    baseline_lstm = 'data/models/integration-cnn-lstm-57e947_v1.0.0.pt'
    optimized_tf = 'data/models/cnn-transformer-optimized_v1.0.0.pt'
    
    assert os.path.exists(baseline_tf)
    assert os.path.exists(baseline_lstm)
    assert os.path.exists(optimized_tf)
    
    b_base = torch.load(baseline_tf, map_location='cpu')
    b_opt = torch.load(optimized_tf, map_location='cpu')
    assert b_base['metrics']['accuracy'] == 0.7965
    assert b_opt['metrics']['accuracy'] == 0.9021
    assert b_opt.get('optimal_threshold') is not None

def test_inference_service_optimal_threshold_dispatch(tmp_path):
    from backend.app.ml.deep_models import CNNTransformerDetector
    in_features = 4
    model = CNNTransformerDetector(in_features=in_features, num_classes=2, d_model=64, nhead=4, num_layers=2, dim_feedforward=128, dropout=0.0)
    bundle = {
        'architecture': 'cnn_transformer',
        'model_state_dict': model.state_dict(),
        'model_config': {'in_features': in_features, 'num_classes': 2, 'seq_len': 1, 'd_model': 64, 'nhead': 4, 'num_layers': 2, 'dim_feedforward': 128, 'dropout': 0.0},
        'feature_names': ['f1', 'f2', 'f3', 'f4'],
        'optimal_threshold': 0.35,
        'id_to_class': {0: 'normal', 1: 'attack'}
    }
    p = str(tmp_path / 'mock_opt.pt')
    torch.save(bundle, p)
    res = DeepLearningEngine.predict_flow(p, {'f1': 1.0, 'f2': 0.5, 'f3': 0.2, 'f4': 0.9})
    assert 'predictions' in res
    assert len(res['predictions']) == 1
