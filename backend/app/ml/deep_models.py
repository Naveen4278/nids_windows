import os
import time
import math
import uuid
import hashlib
import threading
import datetime
from pathlib import Path
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import Dataset, DataLoader
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix, classification_report
from backend.app.config import settings
from backend.app.core.storage import StorageManager
from backend.app.core.hardware import HardwareGovernor
from backend.app.logging_config import logger
_DL_TRAINING_CONCURRENCY_LOCK = threading.Lock()

def sync_device(device: torch.device) -> None:
    if device.type == 'mps' and hasattr(torch, 'mps') and hasattr(torch.mps, 'synchronize'):
        torch.mps.synchronize()
    elif device.type == 'cuda' and torch.cuda.is_available():
        torch.cuda.synchronize()

class DLArchitecture(str, Enum):
    CNN_LSTM = 'cnn_lstm'
    CNN_TRANSFORMER = 'cnn_transformer'

class NetworkFlowSequenceDataset(Dataset):

    def __init__(self, features: Union[np.ndarray, pd.DataFrame, torch.Tensor], labels: Union[np.ndarray, pd.Series, torch.Tensor], seq_len: int=5):
        if isinstance(features, pd.DataFrame):
            self.X = torch.tensor(features.values, dtype=torch.float32)
        elif isinstance(features, np.ndarray):
            self.X = torch.tensor(features, dtype=torch.float32)
        else:
            self.X = features.float()
        if isinstance(labels, pd.Series):
            self.y = torch.tensor(labels.values, dtype=torch.long)
        elif isinstance(labels, np.ndarray):
            self.y = torch.tensor(labels, dtype=torch.long)
        else:
            self.y = labels.long()
        self.seq_len = max(1, seq_len)
        self.n_samples = self.X.shape[0]
        if self.n_samples < self.seq_len:
            repeat_factor = self.seq_len // self.n_samples + 1
            self.X = self.X.repeat(repeat_factor, 1)[:self.seq_len]
            self.y = self.y.repeat(repeat_factor)[:self.seq_len]
            self.n_samples = self.seq_len
        self.num_windows = self.n_samples - self.seq_len + 1

    def __len__(self) -> int:
        return self.num_windows

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, torch.Tensor]:
        x_window = self.X[idx:idx + self.seq_len]
        y_target = self.y[idx + self.seq_len - 1]
        return (x_window, y_target)

class PositionalEncoding(nn.Module):

    def __init__(self, d_model: int, max_len: int=500, dropout: float=0.1):
        super().__init__()
        self.dropout = nn.Dropout(p=dropout)
        pe = torch.zeros(max_len, d_model)
        position = torch.arange(0, max_len, dtype=torch.float).unsqueeze(1)
        div_term = torch.exp(torch.arange(0, d_model, 2).float() * (-math.log(10000.0) / d_model))
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        pe = pe.unsqueeze(0)
        self.register_buffer('pe', pe)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        seq_len = x.size(1)
        x = x + self.pe[:, :seq_len, :]
        return self.dropout(x)

class CNNLSTMDetector(nn.Module):

    def __init__(self, in_features: int, num_classes: int=2, conv_channels: int=64, lstm_hidden: int=64, lstm_layers: int=2, dropout: float=0.2):
        super().__init__()
        self.in_features = in_features
        self.num_classes = num_classes
        self.conv1 = nn.Conv1d(in_channels=in_features, out_channels=conv_channels, kernel_size=3, padding=1)
        self.bn1 = nn.BatchNorm1d(conv_channels)
        self.relu = nn.ReLU()
        self.conv_dropout = nn.Dropout(dropout)
        self.lstm = nn.LSTM(input_size=conv_channels, hidden_size=lstm_hidden, num_layers=lstm_layers, batch_first=True, bidirectional=True, dropout=dropout if lstm_layers > 1 else 0.0)
        lstm_out_dim = lstm_hidden * 2
        self.classifier = nn.Sequential(nn.Linear(lstm_out_dim, 64), nn.LayerNorm(64), nn.ReLU(), nn.Dropout(dropout), nn.Linear(64, num_classes))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.dim() == 2:
            x = x.unsqueeze(1)
        x_conv = x.permute(0, 2, 1)
        x_conv = self.relu(self.bn1(self.conv1(x_conv)))
        x_conv = self.conv_dropout(x_conv)
        x_lstm_in = x_conv.permute(0, 2, 1)
        lstm_out, (h_n, c_n) = self.lstm(x_lstm_in)
        last_step = lstm_out[:, -1, :]
        mean_pooled = lstm_out.mean(dim=1)
        context = (last_step + mean_pooled) / 2.0
        logits = self.classifier(context)
        return logits

class CNNTransformerDetector(nn.Module):

    def __init__(self, in_features: int, num_classes: int=2, d_model: int=64, nhead: int=4, num_layers: int=2, dim_feedforward: int=128, dropout: float=0.2):
        super().__init__()
        self.in_features = in_features
        self.num_classes = num_classes
        if d_model % nhead != 0:
            d_model = (d_model // nhead + 1) * nhead
        self.d_model = d_model
        self.conv_proj = nn.Conv1d(in_channels=in_features, out_channels=d_model, kernel_size=3, padding=1)
        self.bn = nn.BatchNorm1d(d_model)
        self.relu = nn.ReLU()
        self.proj_dropout = nn.Dropout(dropout)
        self.pos_encoder = PositionalEncoding(d_model=d_model, dropout=dropout)
        encoder_layer = nn.TransformerEncoderLayer(d_model=d_model, nhead=nhead, dim_feedforward=dim_feedforward, dropout=dropout, activation='relu', batch_first=True)
        self.transformer_encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_layers)
        self.classifier = nn.Sequential(nn.Linear(d_model, 64), nn.LayerNorm(64), nn.ReLU(), nn.Dropout(dropout), nn.Linear(64, num_classes))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.dim() == 2:
            x = x.unsqueeze(1)
        x_conv = x.permute(0, 2, 1)
        x_proj = self.relu(self.bn(self.conv_proj(x_conv)))
        x_proj = self.proj_dropout(x_proj)
        x_tokens = x_proj.permute(0, 2, 1)
        x_tokens = self.pos_encoder(x_tokens)
        trans_out = self.transformer_encoder(x_tokens)
        pooled = trans_out.mean(dim=1)
        logits = self.classifier(pooled)
        return logits

class DeepLearningEngine:

    @classmethod
    def get_supported_architectures(cls) -> Dict[str, Dict[str, Any]]:
        return {DLArchitecture.CNN_LSTM.value: {'name': 'CNN-LSTM Neural Network', 'description': '1D Convolutional front-end combined with Bidirectional LSTM for temporal sequence and packet flow correlation.', 'default_params': {'epochs': 10, 'batch_size': 64, 'learning_rate': 0.001, 'seq_len': 5, 'patience': 4, 'dropout': 0.2, 'weight_decay': 0.0001, 'conv_channels': 64, 'lstm_hidden': 64, 'lstm_layers': 2}}, DLArchitecture.CNN_TRANSFORMER.value: {'name': 'CNN-Transformer Neural Network', 'description': '1D Convolutional token projection with multi-head self-attention encoder for global cross-feature and temporal pattern recognition.', 'default_params': {'epochs': 10, 'batch_size': 64, 'learning_rate': 0.001, 'seq_len': 5, 'patience': 4, 'dropout': 0.2, 'weight_decay': 0.0001, 'd_model': 64, 'nhead': 4, 'num_layers': 2, 'dim_feedforward': 128}}}

    @classmethod
    def resolve_device(cls, device_preference: str='mps') -> Tuple[torch.device, bool]:
        pref = device_preference.lower()
        if pref in ['mps', 'auto'] and torch.backends.mps.is_available() and torch.backends.mps.is_built():
            try:
                device = torch.device('mps')
                test_t = torch.ones(2, 2, device=device)
                _ = test_t * 2
                return (device, False)
            except Exception as e:
                logger.warning(f'MPS initialization failed ({e}); falling back to host CPU.')
                return (torch.device('cpu'), True)
        if pref in ['cuda', 'gpu'] and torch.cuda.is_available():
            try:
                device = torch.device('cuda')
                test_t = torch.ones(2, 2, device=device)
                _ = test_t * 2
                return (device, False)
            except Exception as e:
                logger.warning(f'CUDA initialization failed ({e}); falling back to host CPU.')
                return (torch.device('cpu'), True)
        return (torch.device('cpu'), False)

    @classmethod
    def create_model(cls, architecture: str, in_features: int, num_classes: int=2, custom_params: Optional[Dict[str, Any]]=None) -> nn.Module:
        arch_key = architecture.lower().replace('-', '_').replace(' ', '_')
        params = custom_params or {}
        if arch_key == DLArchitecture.CNN_LSTM.value:
            return CNNLSTMDetector(in_features=in_features, num_classes=num_classes, conv_channels=int(params.get('conv_channels', 64)), lstm_hidden=int(params.get('lstm_hidden', 64)), lstm_layers=int(params.get('lstm_layers', 2)), dropout=float(params.get('dropout', 0.2)))
        elif arch_key == DLArchitecture.CNN_TRANSFORMER.value:
            return CNNTransformerDetector(in_features=in_features, num_classes=num_classes, d_model=int(params.get('d_model', 64)), nhead=int(params.get('nhead', 4)), num_layers=int(params.get('num_layers', 2)), dim_feedforward=int(params.get('dim_feedforward', 128)), dropout=float(params.get('dropout', 0.2)))
        else:
            raise ValueError(f"Unsupported deep learning architecture '{architecture}'. Supported: {list(DLArchitecture)}")

    @classmethod
    def train_and_evaluate(cls, architecture: str, X_train: pd.DataFrame, y_train: pd.Series, X_test: pd.DataFrame, y_test: pd.Series, X_val: Optional[pd.DataFrame]=None, y_val: Optional[pd.Series]=None, metadata: Optional[Dict[str, Any]]=None, epochs: int=10, batch_size: int=64, learning_rate: float=0.001, seq_len: int=5, patience: int=4, dropout: float=0.2, weight_decay: float=0.0001, device_preference: str='mps', model_name: Optional[str]=None, version_string: str='v1.0.0', preprocessor_run_id: Optional[str]=None, stage_callback: Optional[Any]=None) -> Dict[str, Any]:
        arch_key = architecture.lower().replace('-', '_').replace(' ', '_')
        if arch_key not in [DLArchitecture.CNN_LSTM.value, DLArchitecture.CNN_TRANSFORMER.value]:
            raise ValueError(f'Unknown architecture: {architecture}')
        meta = metadata or {}
        feature_names = meta.get('feature_names', list(X_train.columns))
        class_to_id = meta.get('class_to_id', {})
        id_to_class = meta.get('id_to_class', {})
        in_features = len(feature_names)
        num_classes = max(2, len(set(y_train.unique()) | set(y_test.unique())))
        logger.info(f'Acquiring PyTorch deep learning concurrency lock for {arch_key}...')
        with _DL_TRAINING_CONCURRENCY_LOCK:
            logger.info('Lock acquired. Checking system resources...')
            HardwareGovernor.ensure_resources_for_job(estimated_ram_gb=1.5, estimated_disk_gb=0.5)
            device, fallback_to_cpu = cls.resolve_device(device_preference)
            logger.info(f'Resolved execution device: {device} (fallback={fallback_to_cpu})')
            if stage_callback:
                stage_callback(5.0, f'Preparing sequence datasets on {device}')
            if X_val is None or y_val is None:
                split_idx = int(len(X_train) * 0.85)
                train_feat, val_feat = (X_train.iloc[:split_idx], X_train.iloc[split_idx:])
                train_labels, val_labels = (y_train.iloc[:split_idx], y_train.iloc[split_idx:])
            else:
                train_feat, val_feat = (X_train, X_val)
                train_labels, val_labels = (y_train, y_val)
            train_dataset = NetworkFlowSequenceDataset(train_feat, train_labels, seq_len=seq_len)
            val_dataset = NetworkFlowSequenceDataset(val_feat, val_labels, seq_len=seq_len)
            test_dataset = NetworkFlowSequenceDataset(X_test, y_test, seq_len=seq_len)
            eff_batch_size = min(batch_size, len(train_dataset))
            train_loader = DataLoader(train_dataset, batch_size=eff_batch_size, shuffle=True, drop_last=False)
            val_loader = DataLoader(val_dataset, batch_size=eff_batch_size, shuffle=False)
            test_loader = DataLoader(test_dataset, batch_size=eff_batch_size, shuffle=False)
            classes_arr, counts = np.unique(train_labels, return_counts=True)
            total_samples = len(train_labels)
            raw_weights = [total_samples / (len(classes_arr) * count) for count in counts]
            weight_tensor = torch.ones(num_classes, dtype=torch.float32)
            for c_id, w in zip(classes_arr, raw_weights):
                if int(c_id) < num_classes:
                    weight_tensor[int(c_id)] = float(w)
            weight_tensor = weight_tensor.to(device)
            model_params = {'dropout': dropout, 'd_model': 64, 'nhead': 4, 'conv_channels': 64, 'lstm_hidden': 64}
            model = cls.create_model(arch_key, in_features=in_features, num_classes=num_classes, custom_params=model_params)
            model = model.to(device)
            criterion = nn.CrossEntropyLoss(weight=weight_tensor)
            optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
            scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=2, min_lr=1e-06)
            clean_name = (model_name or f'{arch_key}_{uuid.uuid4().hex[:8]}').lower().replace(' ', '_')
            checkpoint_path = str(StorageManager.resolve_safe_path('checkpoints', f'{clean_name}_best.pt'))
            best_val_loss = float('inf')
            best_val_acc = 0.0
            patience_counter = 0
            early_stopped = False
            epoch_logs: List[Dict[str, Any]] = []
            t_train_start = time.perf_counter()
            logger.info(f'Starting {epochs} epochs of {arch_key} training on {device}...')
            for epoch in range(1, epochs + 1):
                t_ep_start = time.perf_counter()
                model.train()
                running_loss = 0.0
                train_correct = 0
                train_total = 0
                for batch_x, batch_y in train_loader:
                    batch_x, batch_y = (batch_x.to(device), batch_y.to(device))
                    optimizer.zero_grad()
                    try:
                        outputs = model(batch_x)
                        loss = criterion(outputs, batch_y)
                        loss.backward()
                        nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
                        optimizer.step()
                    except Exception as dev_err:
                        if device.type == 'mps':
                            logger.warning(f'MPS step failed ({dev_err}); executing fallback to CPU...')
                            device = torch.device('cpu')
                            fallback_to_cpu = True
                            model = model.to(device)
                            criterion = criterion.to(device)
                            batch_x, batch_y = (batch_x.to(device), batch_y.to(device))
                            outputs = model(batch_x)
                            loss = criterion(outputs, batch_y)
                            loss.backward()
                            optimizer.step()
                        else:
                            raise dev_err
                    running_loss += loss.item() * batch_x.size(0)
                    _, preds = torch.max(outputs, 1)
                    train_correct += (preds == batch_y).sum().item()
                    train_total += batch_y.size(0)
                train_epoch_loss = round(running_loss / max(1, train_total), 4)
                train_epoch_acc = round(train_correct / max(1, train_total) * 100.0, 2)
                model.eval()
                val_loss = 0.0
                val_preds_list = []
                val_true_list = []
                with torch.no_grad():
                    for val_x, val_y in val_loader:
                        val_x, val_y = (val_x.to(device), val_y.to(device))
                        val_out = model(val_x)
                        v_loss = criterion(val_out, val_y)
                        val_loss += v_loss.item() * val_x.size(0)
                        _, v_preds = torch.max(val_out, 1)
                        val_preds_list.extend(v_preds.cpu().numpy())
                        val_true_list.extend(val_y.cpu().numpy())
                val_total = max(1, len(val_true_list))
                val_epoch_loss = round(val_loss / val_total, 4)
                val_epoch_acc = round(float(accuracy_score(val_true_list, val_preds_list)) * 100.0, 2)
                val_epoch_f1 = round(float(f1_score(val_true_list, val_preds_list, average='weighted', zero_division=0)), 4)
                scheduler.step(val_epoch_loss)
                current_lr = optimizer.param_groups[0]['lr']
                t_ep_end = time.perf_counter()
                ep_duration = round(t_ep_end - t_ep_start, 2)
                log_entry = {'epoch': epoch, 'train_loss': train_epoch_loss, 'train_accuracy': train_epoch_acc, 'val_loss': val_epoch_loss, 'val_accuracy': val_epoch_acc, 'val_f1': val_epoch_f1, 'learning_rate': current_lr, 'duration_seconds': ep_duration}
                epoch_logs.append(log_entry)
                logger.info(f'Epoch {epoch}/{epochs} ({ep_duration}s) - Train Loss: {train_epoch_loss:.4f}, Acc: {train_epoch_acc:.1f}% | Val Loss: {val_epoch_loss:.4f}, Acc: {val_epoch_acc:.1f}%, F1: {val_epoch_f1:.4f} [LR: {current_lr}]')
                if stage_callback:
                    pct = 10.0 + epoch / epochs * 65.0
                    stage_callback(pct, f'Epoch {epoch}/{epochs}: Val Loss {val_epoch_loss:.4f}, Val Acc {val_epoch_acc:.1f}%')
                if val_epoch_loss < best_val_loss - 0.0001:
                    best_val_loss = val_epoch_loss
                    best_val_acc = val_epoch_acc
                    patience_counter = 0
                    checkpoint = {'epoch': epoch, 'architecture': arch_key, 'model_state_dict': model.state_dict(), 'optimizer_state_dict': optimizer.state_dict(), 'best_val_loss': best_val_loss, 'best_val_accuracy': best_val_acc, 'hyperparameters': {'in_features': in_features, 'num_classes': num_classes, 'seq_len': seq_len, 'batch_size': batch_size, 'learning_rate': learning_rate, 'dropout': dropout, 'weight_decay': weight_decay, **model_params}}
                    torch.save(checkpoint, checkpoint_path)
                    logger.info(f'Optimal checkpoint saved at epoch {epoch} -> {checkpoint_path}')
                else:
                    patience_counter += 1
                    if patience_counter >= patience:
                        logger.info(f'Early stopping triggered at epoch {epoch} (patience={patience})')
                        early_stopped = True
                        break
            t_train_end = time.perf_counter()
            training_time_seconds = round(t_train_end - t_train_start, 4)
            if os.path.isfile(checkpoint_path):
                best_ckpt = torch.load(checkpoint_path, map_location=device)
                model.load_state_dict(best_ckpt['model_state_dict'])
                logger.info('Restored best checkpoint weights for final evaluation.')
            if stage_callback:
                stage_callback(80.0, 'Benchmarking inference latency on held-out test split')
            model.eval()
            test_preds_list = []
            test_true_list = []
            test_probs_list = []
            bench_count = min(100, len(test_dataset))
            sample_tensor = test_dataset.X[:bench_count].to(device)
            single_sample = sample_tensor[:1]
            with torch.no_grad():
                for _ in range(20):
                    _ = model(sample_tensor)
                sync_device(device)
                single_latencies = []
                for _ in range(50):
                    sync_device(device)
                    t0 = time.perf_counter_ns()
                    _ = model(single_sample)
                    sync_device(device)
                    t1 = time.perf_counter_ns()
                    single_latencies.append((t1 - t0) / 1000000.0)
            latency_ms = round(float(np.mean(single_latencies)), 4)
            if stage_callback:
                stage_callback(85.0, 'Calculating comprehensive test metrics & confusion matrix')
            with torch.no_grad():
                for test_x, test_y in test_loader:
                    test_x, test_y = (test_x.to(device), test_y.to(device))
                    out = model(test_x)
                    probs = torch.softmax(out, dim=1)
                    _, preds = torch.max(out, 1)
                    test_preds_list.extend(preds.cpu().numpy())
                    test_true_list.extend(test_y.cpu().numpy())
                    test_probs_list.extend(probs.cpu().numpy())
            y_test_arr = np.array(test_true_list)
            y_pred_arr = np.array(test_preds_list)
            y_probs_arr = np.array(test_probs_list)
            acc = round(float(accuracy_score(y_test_arr, y_pred_arr)), 4)
            prec = round(float(precision_score(y_test_arr, y_pred_arr, average='weighted', zero_division=0)), 4)
            rec = round(float(recall_score(y_test_arr, y_pred_arr, average='weighted', zero_division=0)), 4)
            f1 = round(float(f1_score(y_test_arr, y_pred_arr, average='weighted', zero_division=0)), 4)
            macro_f1 = round(float(f1_score(y_test_arr, y_pred_arr, average='macro', zero_division=0)), 4)
            weighted_f1 = round(float(f1_score(y_test_arr, y_pred_arr, average='weighted', zero_division=0)), 4)
            conf_mat = confusion_matrix(y_test_arr, y_pred_arr).tolist()
            per_class = classification_report(y_test_arr, y_pred_arr, output_dict=True, zero_division=0)
            auc_roc = None
            try:
                unique_test_classes = np.unique(y_test_arr)
                if len(unique_test_classes) == 2 and y_probs_arr.shape[1] >= 2:
                    auc_roc = round(float(roc_auc_score(y_test_arr, y_probs_arr[:, 1])), 4)
                elif len(unique_test_classes) > 2 and y_probs_arr.shape[1] == len(unique_test_classes):
                    auc_roc = round(float(roc_auc_score(y_test_arr, y_probs_arr, multi_class='ovr', average='weighted')), 4)
            except Exception as auc_err:
                logger.warning(f'Could not compute ROC-AUC: {auc_err}')
                auc_roc = None
            if stage_callback:
                stage_callback(90.0, 'Serializing PyTorch model bundle and calculating SHA-256')
            artifact_filename = f'{clean_name}_{version_string}.pt'
            artifact_path = str(StorageManager.resolve_safe_path('models', artifact_filename))
            bundle: Dict[str, Any] = {'architecture': arch_key, 'model_state_dict': model.state_dict(), 'model_config': {'in_features': in_features, 'num_classes': num_classes, 'seq_len': seq_len, **model_params}, 'hyperparameters': {'epochs': epochs, 'batch_size': batch_size, 'learning_rate': learning_rate, 'seq_len': seq_len, 'dropout': dropout, 'weight_decay': weight_decay}, 'feature_names': feature_names, 'class_to_id': class_to_id, 'id_to_class': id_to_class, 'metrics': {'accuracy': acc, 'precision': prec, 'recall': rec, 'f1_score': f1, 'macro_f1': macro_f1, 'weighted_f1': weighted_f1, 'auc_roc': auc_roc, 'latency_ms': latency_ms, 'training_time_seconds': training_time_seconds, 'best_val_loss': best_val_loss, 'best_val_accuracy': best_val_acc}, 'confusion_matrix': conf_mat, 'per_class_metrics': per_class, 'epoch_logs': epoch_logs, 'preprocessor_run_id': str(preprocessor_run_id) if preprocessor_run_id else None, 'device_used': str(device), 'created_at': datetime.datetime.utcnow().isoformat()}
            torch.save(bundle, artifact_path)
            hasher = hashlib.sha256()
            with open(artifact_path, 'rb') as f:
                while (chunk := f.read(65536)):
                    hasher.update(chunk)
            sha256_checksum = hasher.hexdigest()
            file_size_mb = round(os.path.getsize(artifact_path) / (1024 * 1024), 3)
            if stage_callback:
                stage_callback(95.0, 'Verifying saved artifact reload and inference prediction consistency')
            logger.info(f'Reloading {artifact_path} to verify PyTorch model persistence...')
            reloaded_bundle = torch.load(artifact_path, map_location=device)
            reloaded_model = cls.create_model(architecture=reloaded_bundle['architecture'], in_features=reloaded_bundle['model_config']['in_features'], num_classes=reloaded_bundle['model_config']['num_classes'], custom_params=reloaded_bundle['model_config']).to(device)
            reloaded_model.load_state_dict(reloaded_bundle['model_state_dict'])
            reloaded_model.eval()
            verify_batch = test_dataset.X[:10].to(device)
            with torch.no_grad():
                orig_logits = model(verify_batch)
                reloaded_logits = reloaded_model(verify_batch)
            if not torch.allclose(orig_logits, reloaded_logits, atol=0.0001):
                raise ValueError('PyTorch model reload verification FAILED: predictions differ after serialization!')
            logger.info('PyTorch artifact reload verified: identical tensor outputs confirmed.')
            if device.type == 'mps':
                HardwareGovernor.cleanup_accelerator_memory()
            if stage_callback:
                stage_callback(100.0, 'Deep learning training and verification complete')
            return {'model_name': model_name or f"{cls.get_supported_architectures()[arch_key]['name']} {version_string}", 'architecture': cls.get_supported_architectures()[arch_key]['name'], 'architecture_key': arch_key, 'framework': 'pytorch', 'device_used': str(device), 'fallback_to_cpu': fallback_to_cpu, 'version_string': version_string, 'epochs_completed': len(epoch_logs), 'early_stopped': early_stopped, 'best_val_loss': best_val_loss, 'best_val_accuracy': best_val_acc, 'training_time_seconds': training_time_seconds, 'accuracy': acc, 'precision': prec, 'recall': rec, 'f1_score': f1, 'macro_f1': macro_f1, 'weighted_f1': weighted_f1, 'auc_roc': auc_roc, 'latency_ms': latency_ms, 'confusion_matrix': conf_mat, 'per_class_metrics': per_class, 'epoch_logs': epoch_logs, 'checkpoint_path': checkpoint_path, 'artifact_path': artifact_path, 'sha256_checksum': sha256_checksum, 'file_size_mb': file_size_mb, 'verified': True, 'train_records_count': len(train_dataset), 'test_records_count': len(test_dataset)}

    @classmethod
    def predict_flow(cls, model_artifact_path: str, input_data: Union[Dict[str, Any], List[Dict[str, Any]], pd.DataFrame, np.ndarray, torch.Tensor], device_preference: str='cpu') -> Dict[str, Any]:
        if not os.path.isfile(model_artifact_path):
            raise FileNotFoundError(f'Model artifact not found at {model_artifact_path}')
        device = torch.device('cpu')
        if device_preference.lower() == 'mps' and torch.backends.mps.is_available():
            device = torch.device('mps')
        bundle = torch.load(model_artifact_path, map_location=device)
        model_config = bundle['model_config']
        arch_key = bundle['architecture']
        model = cls.create_model(architecture=arch_key, in_features=model_config['in_features'], num_classes=model_config['num_classes'], custom_params=model_config).to(device)
        model.load_state_dict(bundle['model_state_dict'])
        model.eval()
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
        elif isinstance(input_data, torch.Tensor):
            input_tensor = input_data.to(device)
            input_df = None
        else:
            raise ValueError(f'Unsupported input data type: {type(input_data)}')
        if input_df is not None:
            for col in expected_features:
                if col not in input_df.columns:
                    input_df[col] = 0.0
            aligned = input_df[expected_features].values
            input_tensor = torch.tensor(aligned, dtype=torch.float32, device=device)
        sync_device(device)
        t_start = time.perf_counter_ns()
        threshold = float(bundle.get('optimal_threshold', 0.5))
        with torch.no_grad():
            logits = model(input_tensor)
            probs = torch.softmax(logits, dim=-1)
            if model_config.get('num_classes', 2) == 2 and threshold != 0.5:
                preds = (probs[:, 1] >= threshold).long()
            else:
                preds = torch.argmax(logits, dim=-1)
        sync_device(device)
        t_end = time.perf_counter_ns()
        latency_ms = round((t_end - t_start) / max(1, input_tensor.size(0)) / 1000000.0, 4)
        preds_cpu = preds.cpu().numpy()
        probs_cpu = probs.cpu().numpy()
        results = []
        for i, pred_id in enumerate(preds_cpu):
            pred_int = int(pred_id)
            label_name = id_to_class.get(pred_int, str(pred_int))
            results.append({'predicted_id': pred_int, 'predicted_label': label_name, 'is_attack': pred_int != 0, 'confidence_scores': probs_cpu[i].tolist()})
        return {'total_samples': len(results), 'predictions': results, 'architecture': arch_key, 'inference_latency_ms': latency_ms, 'device_used': str(device)}
