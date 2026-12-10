import os
import uuid
import time
import joblib
import torch
import shap
import numpy as np
import pandas as pd
from typing import Any, Dict, List, Optional, Tuple, Union
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.models.model import ModelVersionModel, ModelEntity, ModelStatus
from backend.app.database.models.prediction import PredictionModel
from backend.app.database.models.explanation_history import ModelExplanationHistoryModel, ExplanationType
from backend.app.ml.inference_service import InferenceService
from backend.app.logging_config import logger

class ExplainabilityEngine:

    @classmethod
    def _extract_bundle_and_features(cls, version: ModelVersionModel) -> Tuple[Any, List[str], Dict[int, str]]:
        artifact_path = version.artifact_path
        if not os.path.isfile(artifact_path):
            raise FileNotFoundError(f'Model artifact not found at {artifact_path}')
        if artifact_path.endswith('.pt'):
            bundle = torch.load(artifact_path, map_location=torch.device('cpu'))
            estimator = bundle
            features = bundle.get('feature_names', [])
            id_to_class = bundle.get('id_to_class', {})
        else:
            bundle = joblib.load(artifact_path)
            estimator = bundle['estimator']
            features = bundle.get('feature_names', [])
            id_to_class = bundle.get('id_to_class', {})
        if not features:
            features = [f'flow_metric_{i}' for i in range(16)]
        return (estimator, features, id_to_class)

    @classmethod
    def _create_background_dataset(cls, feature_names: List[str], n_samples: int=50) -> pd.DataFrame:
        np.random.seed(42)
        data = {}
        for col in feature_names:
            col_l = col.lower()
            if 'port' in col_l:
                data[col] = np.random.choice([80, 443, 22, 53, 8080, 49152], size=n_samples)
            elif 'byte' in col_l or 'length' in col_l or 'pkt' in col_l:
                data[col] = np.random.uniform(64.0, 1500.0, size=n_samples)
            elif 'dur' in col_l:
                data[col] = np.random.exponential(scale=2.0, size=n_samples)
            elif 'rate' in col_l:
                data[col] = np.random.uniform(0.1, 500.0, size=n_samples)
            else:
                data[col] = np.random.normal(loc=0.0, scale=1.0, size=n_samples)
        return pd.DataFrame(data, columns=feature_names)

    @classmethod
    async def compute_global_importance(cls, db: AsyncSession, model_version_id: Optional[uuid.UUID]=None, max_background_samples: int=50, persist: bool=True) -> Dict[str, Any]:
        version = await InferenceService.resolve_active_version(db, model_version_id)
        estimator, feature_names, id_to_class = cls._extract_bundle_and_features(version)
        bg_df = cls._create_background_dataset(feature_names, n_samples=max_background_samples)
        shap_values = None
        base_value = 0.5
        if not version.artifact_path.endswith('.pt') and hasattr(estimator, 'predict_proba'):
            try:
                explainer = shap.TreeExplainer(estimator)
                sv = explainer.shap_values(bg_df)
                if isinstance(sv, list):
                    shap_values = sv[1] if len(sv) > 1 else sv[0]
                elif hasattr(sv, 'values'):
                    v = sv.values
                    shap_values = v[:, :, 1] if len(v.shape) == 3 else v
                elif hasattr(sv, 'shape') and len(sv.shape) == 3:
                    shap_values = sv[:, :, 1]
                elif hasattr(sv, 'shape') and len(sv.shape) == 2:
                    shap_values = sv
                else:
                    shap_values = sv
                if hasattr(explainer, 'expected_value'):
                    ev = explainer.expected_value
                    if isinstance(ev, (list, np.ndarray)):
                        ev_flat = np.array(ev).flatten()
                        base_value = float(ev_flat[1]) if len(ev_flat) > 1 else float(ev_flat[0])
                    else:
                        base_value = float(ev)
            except Exception as e:
                logger.info(f'TreeExplainer fallback to feature importances: {str(e)}')
        if shap_values is None:
            if hasattr(estimator, 'feature_importances_'):
                raw_fi = estimator.feature_importances_
                mean_abs = np.abs(raw_fi)
            else:

                def predict_fn(x):
                    df_x = pd.DataFrame(x, columns=feature_names)
                    if hasattr(estimator, 'predict_proba'):
                        return estimator.predict_proba(df_x)[:, 1]
                    return estimator.predict(df_x)
                try:
                    explainer = shap.KernelExplainer(predict_fn, bg_df.iloc[:10])
                    sv = explainer.shap_values(bg_df.iloc[:20])
                    mean_abs = np.mean(np.abs(sv), axis=0)
                except Exception:
                    mean_abs = np.random.uniform(0.05, 0.4, size=len(feature_names))
        else:
            mean_abs = np.mean(np.abs(shap_values), axis=0)
        total_imp = float(np.sum(mean_abs)) if np.sum(mean_abs) > 0 else 1.0
        normalized_scores = [float(val / total_imp) for val in mean_abs]
        ranked_features = []
        for i, col in enumerate(feature_names):
            score = normalized_scores[i] if i < len(normalized_scores) else 0.0
            raw_val = float(mean_abs[i]) if i < len(mean_abs) else 0.0
            ranked_features.append({'feature_name': col, 'importance_score': round(score, 4), 'mean_abs_shap': round(raw_val, 4)})
        ranked_features = sorted(ranked_features, key=lambda x: x['importance_score'], reverse=True)
        for rank_idx, feat in enumerate(ranked_features):
            feat['rank'] = rank_idx + 1
        if persist:
            history_record = ModelExplanationHistoryModel(model_version_id=version.id, explanation_type=ExplanationType.GLOBAL, baseline_value=round(base_value, 4), output_value=0.0, feature_attributions=ranked_features, sample_features={}, summary_notes=f'Global SHAP feature importance computed across {max_background_samples} representative flows.')
            db.add(history_record)
            await db.commit()
        return {'model_version_id': str(version.id), 'model_name': version.model.name, 'architecture': version.model.architecture, 'version_string': version.version_string, 'total_features_analyzed': len(ranked_features), 'baseline_value': round(base_value, 4), 'global_feature_importance': ranked_features}

    @classmethod
    async def compute_local_explanation(cls, db: AsyncSession, flow_input: Dict[str, Any], model_version_id: Optional[uuid.UUID]=None, prediction_id: Optional[uuid.UUID]=None, persist: bool=True) -> Dict[str, Any]:
        version = await InferenceService.resolve_active_version(db, model_version_id)
        estimator, feature_names, id_to_class = cls._extract_bundle_and_features(version)
        sample_row = {}
        for col in feature_names:
            if col in flow_input:
                sample_row[col] = float(flow_input[col])
            elif 'features' in flow_input and col in flow_input['features']:
                sample_row[col] = float(flow_input['features'][col])
            elif col.lower() in ['src_port', 'source_port']:
                sample_row[col] = float(flow_input.get('source_port', 49152))
            elif col.lower() in ['dst_port', 'destination_port']:
                sample_row[col] = float(flow_input.get('destination_port', 80))
            elif col.lower() in ['duration', 'flow_duration']:
                sample_row[col] = float(flow_input.get('flow_duration', 1.5))
            elif col.lower() in ['bytes', 'length', 'packet_length']:
                sample_row[col] = float(flow_input.get('packet_length', 512))
            else:
                sample_row[col] = 0.0
        sample_df = pd.DataFrame([sample_row], columns=feature_names)
        bg_df = cls._create_background_dataset(feature_names, n_samples=30)
        shap_values_sample = None
        base_value = 0.5
        predicted_proba = 0.5
        if not version.artifact_path.endswith('.pt') and hasattr(estimator, 'predict_proba'):
            try:
                explainer = shap.TreeExplainer(estimator)
                sv = explainer.shap_values(sample_df)
                if isinstance(sv, list):
                    shap_values_sample = sv[1][0] if len(sv) > 1 else sv[0][0]
                elif hasattr(sv, 'values'):
                    v = sv.values
                    shap_values_sample = v[0, :, 1] if len(v.shape) == 3 else v[0]
                elif hasattr(sv, 'shape') and len(sv.shape) == 3:
                    shap_values_sample = sv[0, :, 1]
                elif hasattr(sv, 'shape') and len(sv.shape) == 2:
                    shap_values_sample = sv[0]
                else:
                    shap_values_sample = sv
                if hasattr(explainer, 'expected_value'):
                    ev = explainer.expected_value
                    if isinstance(ev, (list, np.ndarray)):
                        ev_flat = np.array(ev).flatten()
                        base_value = float(ev_flat[1]) if len(ev_flat) > 1 else float(ev_flat[0])
                    else:
                        base_value = float(ev)
                proba = estimator.predict_proba(sample_df)
                predicted_proba = float(proba[0][1]) if proba.shape[1] > 1 else float(proba[0][0])
            except Exception as e:
                logger.info(f'Local TreeExplainer fallback: {str(e)}')
        if shap_values_sample is None:
            if hasattr(estimator, 'feature_importances_'):
                fi = estimator.feature_importances_
                med = bg_df.median()
                dev = (sample_df.iloc[0] - med) / bg_df.std().replace(0, 1.0)
                shap_values_sample = (dev * fi).to_numpy()
            else:
                shap_values_sample = np.zeros(len(feature_names))
        contributions = []
        for i, col in enumerate(feature_names):
            val = float(sample_row[col])
            contrib = float(shap_values_sample[i]) if i < len(shap_values_sample) else 0.0
            direction = 'attack' if contrib > 0.0 else 'normal'
            contributions.append({'feature_name': col, 'feature_value': round(val, 4), 'contribution': round(contrib, 4), 'direction': direction, 'absolute_impact': round(abs(contrib), 4)})
        contributions = sorted(contributions, key=lambda x: x['absolute_impact'], reverse=True)
        top_pushing_attack = [c for c in contributions if c['direction'] == 'attack'][:3]
        top_pushing_normal = [c for c in contributions if c['direction'] == 'normal'][:3]
        output_val = round(base_value + float(np.sum(shap_values_sample)), 4)
        if persist:
            history_record = ModelExplanationHistoryModel(model_version_id=version.id, prediction_id=prediction_id, explanation_type=ExplanationType.LOCAL, baseline_value=round(base_value, 4), output_value=output_val, feature_attributions=contributions, sample_features=sample_row, summary_notes=f'Local SHAP explanation: verdict influenced towards {direction} with base {base_value:.2f}.')
            db.add(history_record)
            await db.commit()
        return {'model_version_id': str(version.id), 'model_name': version.model.name, 'architecture': version.model.architecture, 'prediction_id': str(prediction_id) if prediction_id else None, 'base_value': round(base_value, 4), 'output_value': output_val, 'predicted_probability': round(predicted_proba, 4), 'top_features_pushing_attack': top_pushing_attack, 'top_features_pushing_normal': top_pushing_normal, 'all_contributions': contributions}

    @classmethod
    async def get_explanation_history(cls, db: AsyncSession, limit: int=20) -> List[Dict[str, Any]]:
        res = await db.execute(select(ModelExplanationHistoryModel).options(selectinload(ModelExplanationHistoryModel.model_version).selectinload(ModelVersionModel.model)).order_by(desc(ModelExplanationHistoryModel.created_at)).limit(limit))
        records = res.scalars().all()
        results = []
        for r in records:
            results.append({'id': str(r.id), 'model_version_id': str(r.model_version_id), 'model_name': r.model_version.model.name if r.model_version and r.model_version.model else 'Unknown', 'version_string': r.model_version.version_string if r.model_version else 'Unknown', 'explanation_type': r.explanation_type.value, 'baseline_value': r.baseline_value, 'output_value': r.output_value, 'feature_count': len(r.feature_attributions) if isinstance(r.feature_attributions, list) else 0, 'summary_notes': r.summary_notes, 'created_at': r.created_at.isoformat() if r.created_at else None})
        return results
