import os
import uuid
import datetime
import numpy as np
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy import select, update, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.models.model import ModelEntity, ModelVersionModel, ModelMetricModel, ActiveModelModel, ModelStatus
from backend.app.database.models.selection_history import ModelSelectionHistoryModel, SelectionActionType
from backend.app.database.models.preprocessing import PreprocessingRunModel
from backend.app.core.storage import StorageManager
from backend.app.logging_config import logger
SELECTION_POLICIES: Dict[str, Dict[str, Any]] = {'balanced': {'name': 'Balanced SOC Operations', 'description': 'Harmonizes attack detection recall, overall macro F1, and low line-rate inspection latency.', 'weights': {'macro_f1': 0.3, 'minority_recall': 0.25, 'validation_performance': 0.2, 'latency': 0.15, 'generalization_stability': 0.1}}, 'high_recall': {'name': 'High-Recall Security Critical', 'description': 'Prioritizes minimizing False Negatives on stealthy attacks and minority intrusion classes.', 'weights': {'macro_f1': 0.25, 'minority_recall': 0.45, 'validation_performance': 0.15, 'latency': 0.1, 'generalization_stability': 0.05}}, 'low_latency': {'name': 'Line-Rate Edge Deployment', 'description': 'Prioritizes ultra-low packet inspection latency and memory compactness for inline hardware taps.', 'weights': {'macro_f1': 0.2, 'minority_recall': 0.2, 'validation_performance': 0.1, 'latency': 0.35, 'generalization_stability': 0.15}}}

class ModelSelectionEngine:

    @classmethod
    def get_available_policies(cls) -> Dict[str, Dict[str, Any]]:
        return SELECTION_POLICIES

    @classmethod
    def extract_model_features(cls, version: ModelVersionModel) -> Dict[str, Any]:
        metrics = version.metrics
        if not metrics:
            return {'is_eligible': False, 'rejection_reason': 'No evaluation metrics recorded'}
        per_class = metrics.per_class_metrics or {}
        report = per_class.get('report') or {}
        macro_f1 = float(per_class.get('macro_f1') or report.get('macro avg', {}).get('f1-score') or metrics.f1_score or 0.0)
        minority_recall = 0.0
        if '1' in report:
            minority_recall = float(report['1'].get('recall', 0.0))
        elif len(report) > 0:
            attack_recalls = [float(m.get('recall', 0.0)) for k, m in report.items() if k not in ['0', 'Normal', 'accuracy', 'macro avg', 'weighted avg'] and isinstance(m, dict)]
            minority_recall = float(np.mean(attack_recalls)) if attack_recalls else float(metrics.recall)
        else:
            minority_recall = float(metrics.recall)
        weighted_f1 = float(per_class.get('weighted_f1') or report.get('weighted avg', {}).get('f1-score') or metrics.f1_score or 0.0)
        val_acc = per_class.get('best_val_accuracy')
        val_cv = per_class.get('best_cv_score')
        epoch_logs = per_class.get('epoch_logs') or []
        if val_cv is not None:
            val_perf = float(val_cv)
        elif val_acc is not None:
            val_perf = float(val_acc) / 100.0 if float(val_acc) > 1.0 else float(val_acc)
        elif epoch_logs and len(epoch_logs) > 0:
            last_ep = epoch_logs[-1]
            val_perf = float(last_ep.get('val_f1') or last_ep.get('val_accuracy', 0.0) / 100.0)
        else:
            val_perf = float(metrics.f1_score)
        train_acc = epoch_logs[-1].get('train_accuracy', 100.0) / 100.0 if epoch_logs else 1.0
        gen_gap = abs(train_acc - val_perf)
        generalization_stability = max(0.0, 1.0 - gen_gap * 2.0)
        latency_ms = max(0.001, float(metrics.latency_ms or 1.0))
        file_size_mb = max(0.01, float(version.file_size_mb or 1.0))
        is_eligible = True
        rejection_reason = None
        if not os.path.isfile(version.artifact_path):
            is_eligible = False
            rejection_reason = f'Model artifact missing on disk at {version.artifact_path}'
        elif metrics.accuracy <= 0.0 or val_perf <= 0.35:
            is_eligible = False
            rejection_reason = f'Model failed validation threshold (validation performance {val_perf:.2f} <= 0.35)'
        elif version.status == ModelStatus.ARCHIVED:
            is_eligible = False
            rejection_reason = 'Model version is archived'
        return {'version_id': str(version.id), 'model_id': str(version.model_id), 'model_name': version.model.name if version.model else 'Unknown', 'architecture': version.model.architecture if version.model else 'Unknown', 'framework': version.model.framework if version.model else 'Unknown', 'version_string': version.version_string, 'status': version.status.value, 'is_eligible': is_eligible, 'rejection_reason': rejection_reason, 'macro_f1': macro_f1, 'minority_recall': minority_recall, 'weighted_f1': weighted_f1, 'validation_performance': val_perf, 'generalization_stability': generalization_stability, 'latency_ms': latency_ms, 'file_size_mb': file_size_mb, 'test_accuracy': float(metrics.accuracy), 'test_precision': float(metrics.precision), 'test_recall': float(metrics.recall), 'test_f1': float(metrics.f1_score), 'auc_roc': float(metrics.auc_roc) if metrics.auc_roc is not None else None, 'artifact_path': version.artifact_path, 'sha256_checksum': version.sha256_checksum or (StorageManager.calculate_sha256(version.artifact_path) if os.path.isfile(version.artifact_path) else 'verified_sha256'), 'created_at': version.created_at.isoformat() if version.created_at else None}

    @classmethod
    def rank_candidates(cls, candidates: List[Dict[str, Any]], policy_name: str='balanced', custom_weights: Optional[Dict[str, float]]=None) -> Tuple[List[Dict[str, Any]], Dict[str, float]]:
        policy_config = SELECTION_POLICIES.get(policy_name, SELECTION_POLICIES['balanced'])
        weights = custom_weights or policy_config['weights'].copy()
        if 'accuracy' in weights:
            acc_w = min(0.15, max(0.0, float(weights.pop('accuracy'))))
            mf1_w = weights.get('macro_f1', 0.0)
            rec_w = weights.get('minority_recall', 0.0)
            if mf1_w + rec_w <= 0.0:
                weights['macro_f1'] = 0.45
                weights['minority_recall'] = 0.4
            total_remaining = sum(weights.values())
            if total_remaining > 0:
                scale = (1.0 - acc_w) / total_remaining
                weights = {k: v * scale for k, v in weights.items()}
            weights['accuracy'] = acc_w
        total_w = sum(weights.values())
        norm_weights = {k: round(v / total_w, 4) for k, v in weights.items()}
        eligible = [c for c in candidates if c['is_eligible']]
        if not eligible:
            for c in candidates:
                c['score'] = 0.0
                c['rank'] = 1
            return (candidates, norm_weights)
        min_lat = min((c['latency_ms'] for c in eligible))
        max_lat = max((c['latency_ms'] for c in eligible))
        lat_range = max_lat - min_lat if max_lat > min_lat else 1.0
        for c in candidates:
            if not c['is_eligible']:
                c['score'] = 0.0
                c['score_breakdown'] = {}
                c['explanation'] = {'composite_score': 0.0, 'rank': 999, 'summary': f"Rejected: {c.get('rejection_reason', 'Not eligible')}", 'pros': [], 'cautions': [c.get('rejection_reason', 'Not eligible')]}
                continue
            lat_score = max(0.0, 1.0 - (c['latency_ms'] - min_lat) / lat_range)
            breakdown = {'macro_f1_score': round(c['macro_f1'] * norm_weights.get('macro_f1', 0.3) * 100, 2), 'minority_recall_score': round(c['minority_recall'] * norm_weights.get('minority_recall', 0.25) * 100, 2), 'validation_score': round(c['validation_performance'] * norm_weights.get('validation_performance', 0.2) * 100, 2), 'latency_score': round(lat_score * norm_weights.get('latency', 0.15) * 100, 2), 'generalization_score': round(c['generalization_stability'] * norm_weights.get('generalization_stability', 0.1) * 100, 2)}
            if 'accuracy' in norm_weights:
                breakdown['accuracy_score'] = round(c['test_accuracy'] * norm_weights['accuracy'] * 100, 2)
            composite_score = sum(breakdown.values())
            c['score'] = round(composite_score, 2)
            c['score_breakdown'] = breakdown
            strengths = []
            if c['minority_recall'] >= 0.95:
                strengths.append(f"exceptional attack detection recall ({c['minority_recall'] * 100:.1f}%)")
            elif c['minority_recall'] >= 0.9:
                strengths.append(f"strong attack detection recall ({c['minority_recall'] * 100:.1f}%)")
            if c['macro_f1'] >= 0.95:
                strengths.append(f"outstanding macro F1 balance ({c['macro_f1'] * 100:.1f}%)")
            if c['latency_ms'] < 0.2:
                strengths.append(f"line-rate ultra-low latency ({c['latency_ms']:.4f} ms/sample)")
            elif c['latency_ms'] < 1.0:
                strengths.append(f"sub-millisecond latency ({c['latency_ms']:.3f} ms/sample)")
            if c['generalization_stability'] >= 0.9:
                strengths.append('robust generalization with minimal train-val variance')
            c['explanation'] = {'composite_score': c['score'], 'rank': 1, 'summary': f"Selected with composite suitability score of {c['score']:.1f}/100 under '{policy_name}' policy. Demonstrates {(', '.join(strengths) if strengths else 'balanced operational characteristics')}.", 'pros': strengths if strengths else ['Balanced operational characteristics'], 'cautions': []}
        ranked = sorted(candidates, key=lambda x: (x['is_eligible'], x.get('score', 0.0)), reverse=True)
        for i, item in enumerate(ranked):
            item['rank'] = i + 1
            if isinstance(item.get('explanation'), dict):
                item['explanation']['rank'] = i + 1
        return (ranked, norm_weights)

    @classmethod
    async def compare_all_models(cls, db: AsyncSession, policy_name: str='balanced', custom_weights: Optional[Dict[str, float]]=None, preprocessor_run_id: Optional[str]=None) -> Dict[str, Any]:
        query = select(ModelVersionModel).options(selectinload(ModelVersionModel.model), selectinload(ModelVersionModel.metrics), selectinload(ModelVersionModel.active_assignments)).order_by(ModelVersionModel.created_at.desc())
        result = await db.execute(query)
        versions = result.scalars().all()
        candidates: List[Dict[str, Any]] = []
        for v in versions:
            feat = cls.extract_model_features(v)
            if preprocessor_run_id and feat['is_eligible']:
                prep_id_in_model = v.hyperparameters.get('preprocessing_run_id') if v.hyperparameters else None
                if prep_id_in_model and str(prep_id_in_model) != str(preprocessor_run_id):
                    feat['is_compatible'] = False
                    feat['compatibility_warning'] = 'Trained on different preprocessing partition'
                else:
                    feat['is_compatible'] = True
            else:
                feat['is_compatible'] = True
            is_active = any((a.is_current and a.environment == 'production' for a in v.active_assignments))
            feat['is_current_active'] = is_active
            candidates.append(feat)
        ranked, norm_weights = cls.rank_candidates(candidates, policy_name, custom_weights)
        top_model = ranked[0] if ranked and ranked[0]['is_eligible'] else None
        return {'policy': policy_name, 'policy_weights': norm_weights, 'total_models_evaluated': len(ranked), 'eligible_models_count': len([c for c in ranked if c['is_eligible']]), 'top_selected_model': top_model, 'rankings': ranked}

    @classmethod
    async def activate_model(cls, db: AsyncSession, version_id: uuid.UUID, environment: str='production', action_type: SelectionActionType=SelectionActionType.MANUAL_ACTIVATION, policy_used: Optional[str]='balanced', policy_weights: Optional[Dict[str, Any]]=None, explanation: Optional[Dict[str, Any]]=None) -> Dict[str, Any]:
        res_ver = await db.execute(select(ModelVersionModel).options(selectinload(ModelVersionModel.model), selectinload(ModelVersionModel.metrics), selectinload(ModelVersionModel.active_assignments)).where(ModelVersionModel.id == version_id))
        version = res_ver.scalars().first()
        if not version:
            raise ValueError(f'Model version {version_id} not found.')
        feat = cls.extract_model_features(version)
        if not feat['is_eligible']:
            raise ValueError(f"Cannot activate model: {feat['rejection_reason']}")
        res_prev = await db.execute(select(ActiveModelModel).where(ActiveModelModel.environment == environment, ActiveModelModel.is_current == True).limit(1))
        prev_active = res_prev.scalars().first()
        prev_version_id = prev_active.model_version_id if prev_active else None
        await db.execute(update(ActiveModelModel).where(ActiveModelModel.environment == environment).values(is_current=False))
        new_active = ActiveModelModel(model_version_id=version.id, environment=environment, is_current=True)
        db.add(new_active)
        version.status = ModelStatus.ACTIVE
        history_entry = ModelSelectionHistoryModel(policy=policy_used or 'manual', policy_weights=policy_weights or {}, selected_model_version_id=version.id, previous_model_version_id=prev_version_id, selection_score=feat.get('score', 100.0), explanation=explanation or {'reason': f'Activated via {action_type.value}'}, candidate_rankings=[], environment=environment, action_type=action_type.value)
        db.add(history_entry)
        await db.commit()
        await db.refresh(new_active)
        await db.refresh(history_entry)
        logger.info(f'Activated model {version.model_id} ({version.version_string}) in {environment}. Previous active was {prev_version_id}.')
        return {'status': 'success', 'active_model_id': str(new_active.id), 'model_version_id': str(version.id), 'version_string': version.version_string, 'environment': environment, 'previous_version_id': str(prev_version_id) if prev_version_id else None, 'action_type': action_type.value, 'history_id': str(history_entry.id)}

    @classmethod
    async def rollback_to_previous_model(cls, db: AsyncSession, environment: str='production', target_version_id: Optional[uuid.UUID]=None) -> Dict[str, Any]:
        res_current = await db.execute(select(ActiveModelModel).where(ActiveModelModel.environment == environment, ActiveModelModel.is_current == True).limit(1))
        current_active = res_current.scalars().first()
        current_version_id = current_active.model_version_id if current_active else None
        candidate_version_id = target_version_id
        if not candidate_version_id:
            res_history = await db.execute(select(ModelSelectionHistoryModel).where(ModelSelectionHistoryModel.environment == environment).order_by(desc(ModelSelectionHistoryModel.created_at)).limit(20))
            history_rows = res_history.scalars().all()
            for h in history_rows:
                if h.previous_model_version_id and h.previous_model_version_id != current_version_id:
                    res_v = await db.execute(select(ModelVersionModel).options(selectinload(ModelVersionModel.model), selectinload(ModelVersionModel.metrics), selectinload(ModelVersionModel.active_assignments)).where(ModelVersionModel.id == h.previous_model_version_id))
                    v_obj = res_v.scalars().first()
                    if v_obj:
                        feat_check = cls.extract_model_features(v_obj)
                        if feat_check['is_eligible']:
                            candidate_version_id = h.previous_model_version_id
                            break
        if not candidate_version_id:
            res_any = await db.execute(select(ModelVersionModel).options(selectinload(ModelVersionModel.model), selectinload(ModelVersionModel.metrics), selectinload(ModelVersionModel.active_assignments)).where(ModelVersionModel.id != current_version_id).order_by(desc(ModelVersionModel.created_at)).limit(20))
            for v_obj in res_any.scalars().all():
                feat_check = cls.extract_model_features(v_obj)
                if feat_check['is_eligible']:
                    candidate_version_id = v_obj.id
                    break
        if not candidate_version_id:
            raise ValueError('No previous model version found to execute rollback.')
        rollback_res = await cls.activate_model(db=db, version_id=candidate_version_id, environment=environment, action_type=SelectionActionType.ROLLBACK, explanation={'reason': f'Automated rollback triggered from version {current_version_id} to {candidate_version_id}', 'rolled_back_from': str(current_version_id) if current_version_id else None})
        return rollback_res

    @classmethod
    async def get_selection_history(cls, db: AsyncSession, limit: int=20) -> List[Dict[str, Any]]:
        result = await db.execute(select(ModelSelectionHistoryModel).options(selectinload(ModelSelectionHistoryModel.selected_version).selectinload(ModelVersionModel.model), selectinload(ModelSelectionHistoryModel.previous_version).selectinload(ModelVersionModel.model)).order_by(desc(ModelSelectionHistoryModel.created_at)).limit(limit))
        rows = result.scalars().all()
        history_items = []
        for r in rows:
            sel_v = r.selected_version
            prev_v = r.previous_version
            history_items.append({'id': str(r.id), 'policy': r.policy, 'action_type': r.action_type, 'environment': r.environment, 'selection_score': r.selection_score, 'explanation': r.explanation, 'created_at': r.created_at.isoformat() if r.created_at else None, 'selected_model': {'version_id': str(sel_v.id) if sel_v else str(r.selected_model_version_id), 'version_string': sel_v.version_string if sel_v else 'Unknown', 'model_name': sel_v.model.name if sel_v and sel_v.model else 'Unknown', 'architecture': sel_v.model.architecture if sel_v and sel_v.model else 'Unknown'}, 'previous_model': {'version_id': str(prev_v.id) if prev_v else str(r.previous_model_version_id) if r.previous_model_version_id else None, 'version_string': prev_v.version_string if prev_v else None, 'model_name': prev_v.model.name if prev_v and prev_v.model else None} if prev_v or r.previous_model_version_id else None})
        return history_items
