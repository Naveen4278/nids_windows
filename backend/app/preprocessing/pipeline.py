import joblib
import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple, Union
from sklearn.preprocessing import StandardScaler, MinMaxScaler, RobustScaler, OneHotEncoder, OrdinalEncoder
from sklearn.impute import SimpleImputer
from sklearn.feature_selection import VarianceThreshold

class EnhancedPreprocessingPipeline:
    NON_PREDICTIVE_COLUMNS = ['id', 'pkseqid', 'flow_id', 'flow id', 'timestamp', 'time', 'seq', 'saddr', 'daddr', 'src_ip', 'dst_ip', 'source ip', 'destination ip']

    def __init__(self, scaler_type: str='standard', encoding_type: str='onehot', imputation_strategy: str='median', target_mode: str='binary', feature_selection_strategy: str='variance_threshold', variance_threshold_val: float=0.0001, drop_identifiers: bool=True):
        self.scaler_type = scaler_type.lower()
        self.encoding_type = encoding_type.lower()
        self.imputation_strategy = imputation_strategy.lower()
        self.target_mode = target_mode.lower()
        self.feature_selection_strategy = feature_selection_strategy.lower()
        self.variance_threshold_val = variance_threshold_val
        self.drop_identifiers = drop_identifiers
        self.is_fitted: bool = False
        self.input_feature_names: List[str] = []
        self.dropped_identifier_cols: List[str] = []
        self.numeric_cols: List[str] = []
        self.categorical_cols: List[str] = []
        self.constant_cols_dropped: List[str] = []
        self.infinite_bounds: Dict[str, Tuple[float, float]] = {}
        self.numeric_imputer: Optional[SimpleImputer] = None
        self.categorical_imputer: Optional[SimpleImputer] = None
        self.categorical_encoder: Optional[Union[OneHotEncoder, OrdinalEncoder]] = None
        self.scaler: Optional[Union[StandardScaler, MinMaxScaler, RobustScaler]] = None
        self.feature_selector: Optional[VarianceThreshold] = None
        self.encoded_feature_names_: List[str] = []
        self.final_feature_names_: List[str] = []
        self.target_column_name: Optional[str] = None
        self.class_to_id_: Dict[str, int] = {}
        self.id_to_class_: Dict[int, str] = {}
        self.class_weights_: Dict[int, float] = {}

    def fit(self, X: pd.DataFrame, y: pd.Series, target_col_name: Optional[str]=None) -> 'EnhancedPreprocessingPipeline':
        self.target_column_name = target_col_name or 'Label'
        X_df = X.copy()
        X_df.columns = [str(c).strip() for c in X_df.columns]
        self.input_feature_names = list(X_df.columns)
        if self.drop_identifiers:
            for col in list(X_df.columns):
                col_clean = col.lower().replace('-', '_').replace(' ', '_')
                if col_clean in self.NON_PREDICTIVE_COLUMNS:
                    self.dropped_identifier_cols.append(col)
                    X_df.drop(columns=[col], inplace=True)
        self.numeric_cols = [c for c in X_df.columns if pd.api.types.is_numeric_dtype(X_df[c])]
        self.categorical_cols = [c for c in X_df.columns if c not in self.numeric_cols]
        for col in self.numeric_cols:
            series = X_df[col].dropna()
            finite_mask = np.isfinite(series)
            finite_vals = series[finite_mask]
            if not finite_vals.empty:
                upper = float(np.percentile(finite_vals, 99.9))
                lower = float(finite_vals.min())
            else:
                upper, lower = (1000000.0, 0.0)
            self.infinite_bounds[col] = (lower, upper)
            X_df[col] = X_df[col].replace([np.inf], upper).replace([-np.inf], lower)
        if self.numeric_cols:
            strategy = self.imputation_strategy if self.imputation_strategy in ['mean', 'median'] else 'median'
            self.numeric_imputer = SimpleImputer(strategy=strategy)
            self.numeric_imputer.fit(X_df[self.numeric_cols])
        if self.categorical_cols:
            self.categorical_imputer = SimpleImputer(strategy='most_frequent')
            self.categorical_imputer.fit(X_df[self.categorical_cols])
        X_imputed = self._impute_dataframe(X_df)
        intermediate_features = []
        if self.categorical_cols:
            if self.encoding_type == 'onehot':
                self.categorical_encoder = OneHotEncoder(handle_unknown='ignore', sparse_output=False)
                self.categorical_encoder.fit(X_imputed[self.categorical_cols])
                cat_encoded_names = list(self.categorical_encoder.get_feature_names_out(self.categorical_cols))
            else:
                self.categorical_encoder = OrdinalEncoder(handle_unknown='use_encoded_value', unknown_value=-1)
                self.categorical_encoder.fit(X_imputed[self.categorical_cols])
                cat_encoded_names = self.categorical_cols
            intermediate_features.extend(cat_encoded_names)
        intermediate_features.extend(self.numeric_cols)
        self.encoded_feature_names_ = intermediate_features
        X_transformed_step = self._encode_and_assemble(X_imputed)
        if self.scaler_type == 'minmax':
            self.scaler = MinMaxScaler()
        elif self.scaler_type == 'robust':
            self.scaler = RobustScaler()
        else:
            self.scaler = StandardScaler()
        self.scaler.fit(X_transformed_step)
        X_scaled = self.scaler.transform(X_transformed_step)
        if self.feature_selection_strategy == 'variance_threshold':
            self.feature_selector = VarianceThreshold(threshold=self.variance_threshold_val)
            self.feature_selector.fit(X_scaled)
            support_mask = self.feature_selector.get_support()
            self.final_feature_names_ = [name for name, keep in zip(self.encoded_feature_names_, support_mask) if keep]
        else:
            self.final_feature_names_ = list(self.encoded_feature_names_)
        if not self.final_feature_names_:
            self.final_feature_names_ = list(self.encoded_feature_names_)
            self.feature_selector = None
        self._fit_target(y)
        self.is_fitted = True
        return self

    def transform(self, X: pd.DataFrame) -> np.ndarray:
        if not self.is_fitted:
            raise ValueError('Preprocessing pipeline must be fitted on training data before calling transform().')
        X_df = X.copy()
        X_df.columns = [str(c).strip() for c in X_df.columns]
        for col in self.numeric_cols:
            if col not in X_df.columns:
                lower, upper = self.infinite_bounds.get(col, (0.0, 0.0))
                X_df[col] = (lower + upper) / 2.0
        for col in self.categorical_cols:
            if col not in X_df.columns:
                X_df[col] = 'missing'
        for col in self.numeric_cols:
            lower, upper = self.infinite_bounds.get(col, (-1000000.0, 1000000.0))
            X_df[col] = X_df[col].replace([np.inf], upper).replace([-np.inf], lower)
        X_imputed = self._impute_dataframe(X_df)
        X_assembled = self._encode_and_assemble(X_imputed)
        X_scaled = self.scaler.transform(X_assembled)
        if self.feature_selector is not None:
            X_out = self.feature_selector.transform(X_scaled)
        else:
            X_out = X_scaled
        return X_out.astype(np.float32)

    def _impute_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        df_out = pd.DataFrame(index=df.index)
        if self.numeric_cols and self.numeric_imputer:
            num_data = self.numeric_imputer.transform(df[self.numeric_cols])
            for i, col in enumerate(self.numeric_cols):
                df_out[col] = num_data[:, i]
        if self.categorical_cols and self.categorical_imputer:
            cat_data = self.categorical_imputer.transform(df[self.categorical_cols].astype(str))
            for i, col in enumerate(self.categorical_cols):
                df_out[col] = cat_data[:, i]
        return df_out

    def _encode_and_assemble(self, df_imputed: pd.DataFrame) -> np.ndarray:
        arrays = []
        if self.categorical_cols and self.categorical_encoder:
            cat_encoded = self.categorical_encoder.transform(df_imputed[self.categorical_cols].astype(str))
            arrays.append(cat_encoded)
        if self.numeric_cols:
            arrays.append(df_imputed[self.numeric_cols].values)
        if not arrays:
            raise ValueError('No valid features remaining to assemble.')
        return np.hstack(arrays)

    def _fit_target(self, y: pd.Series) -> None:
        y_clean = y.fillna('BENIGN').astype(str)
        unique_classes = sorted(list(y_clean.unique()))
        if self.target_mode == 'binary':
            self.class_to_id_ = {'Normal': 0, 'Attack': 1}
            self.id_to_class_ = {0: 'Normal', 1: 'Attack'}
            y_binary = y_clean.apply(lambda v: 0 if str(v).lower() in ['normal', 'benign', '0'] else 1)
            counts = y_binary.value_counts().to_dict()
            n_samples = len(y_binary)
            for cid in [0, 1]:
                c_count = counts.get(cid, 1)
                self.class_weights_[cid] = float(n_samples / (2.0 * max(c_count, 1)))
        else:
            normal_labels = [c for c in unique_classes if c.lower() in ['normal', 'benign', '0']]
            attack_labels = [c for c in unique_classes if c not in normal_labels]
            ordered_classes = (normal_labels[:1] or ['Normal']) + attack_labels
            self.class_to_id_ = {c: idx for idx, c in enumerate(ordered_classes)}
            self.id_to_class_ = {idx: c for idx, c in enumerate(ordered_classes)}
            counts = y_clean.value_counts().to_dict()
            n_samples = len(y_clean)
            n_classes = len(ordered_classes)
            for c_name, cid in self.class_to_id_.items():
                c_count = counts.get(c_name, 1)
                self.class_weights_[cid] = float(n_samples / (float(n_classes) * max(c_count, 1)))

    def transform_target(self, y: pd.Series) -> np.ndarray:
        normal_label = self.id_to_class_.get(0, 'Normal')
        y_clean = y.fillna(normal_label).astype(str)
        if self.target_mode == 'binary':
            y_out = y_clean.apply(lambda v: 0 if str(v).lower() in ['normal', 'benign', '0'] else 1)
            return y_out.values.astype(np.int64)
        else:
            default_id = 1 if len(self.class_to_id_) > 1 else 0
            y_out = y_clean.apply(lambda v: self.class_to_id_.get(v, default_id))
            return y_out.values.astype(np.int64)

    def inverse_transform_target(self, y_ids: np.ndarray) -> List[str]:
        return [self.id_to_class_.get(int(idx), 'Attack') for idx in y_ids]

    def save(self, filepath: str) -> None:
        joblib.dump(self, filepath, compress=3)

    @classmethod
    def load(cls, filepath: str) -> 'EnhancedPreprocessingPipeline':
        return joblib.load(filepath)
