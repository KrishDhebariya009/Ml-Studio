import os
import numpy as np
import pandas as pd


class DatasetAnalyzer:
    """Reads a dataset file and returns a full statistical profile (meta)."""

    # Column names that strongly suggest an ID / non-feature / datetime role.
    # Substrings are matched against the lower-cased, stripped column name.
    _ID_KEYWORDS = {
        # identifiers
        'id', 'key', 'uuid', 'index', 'idx', 'code', 'url',
        'ip', 'hash', 'token', 'session', 'guid', 'ref',
        # datetime / temporal — should not be used as raw features
        'date', 'time', 'datetime', 'timestamp', 'ts', 'created',
        'updated', 'modified', 'joined', 'joindate', 'dob', 'birth',
        'year', 'month', 'day',
    }
    # Column names that suggest the target variable
    _TARGET_KEYWORDS = {'target', 'label', 'y', 'class', 'output', 'result', 'outcome'}

    # ------------------------------------------------------------------ #
    #  File loading                                                        #
    # ------------------------------------------------------------------ #
    @staticmethod
    def load_dataframe(file_path: str) -> pd.DataFrame:
        ext = os.path.splitext(file_path)[1].lower()
        if ext == '.csv':
            return pd.read_csv(file_path, low_memory=False)
        elif ext in ('.xls', '.xlsx'):
            return pd.read_excel(file_path)
        else:
            raise ValueError(f"Unsupported file type: {ext}")

    # ------------------------------------------------------------------ #
    #  Main analysis                                                       #
    # ------------------------------------------------------------------ #
    @classmethod
    def compute_meta(cls, df: pd.DataFrame) -> dict:
        rows, cols = df.shape

        # --- column type classification ---
        numeric_cols     = df.select_dtypes(include=[np.number]).columns.tolist()
        datetime_cols    = df.select_dtypes(include=['datetime64']).columns.tolist()
        categorical_cols = [
            c for c in df.columns
            if c not in numeric_cols and c not in datetime_cols
        ]

        # --- missing values (only cols with > 0 missing) ---
        missing_summary = {}
        for col in df.columns:
            n = int(df[col].isna().sum())
            if n > 0:
                missing_summary[col] = {
                    'count': n,
                    'pct':   round(n / rows * 100, 2) if rows > 0 else 0.0,
                }

        # --- skewness (numeric only) ---
        skewness = {}
        for col in numeric_cols:
            try:
                val = float(df[col].skew())
                if not np.isnan(val):
                    skewness[col] = round(val, 4)
            except Exception:
                pass

        # --- cardinality (categorical only) ---
        cardinality = {col: int(df[col].nunique()) for col in categorical_cols}

        # --- outlier rates via IQR (numeric only) ---
        outlier_rates = {}
        for col in numeric_cols:
            try:
                series = df[col].dropna()
                q1, q3 = series.quantile(0.25), series.quantile(0.75)
                iqr = q3 - q1
                if iqr > 0:
                    rate = float(
                        ((series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr)).sum()
                        / rows * 100
                    )
                    if rate > 0:
                        outlier_rates[col] = round(rate, 2)
            except Exception:
                pass

        # --- ID candidates ---
        id_candidates = []
        for col in df.columns:
            col_stripped = col.lower().replace('_', '').replace('-', '')
            unique_ratio = df[col].nunique() / rows if rows > 0 else 0
            is_keyword   = any(kw in col_stripped for kw in cls._ID_KEYWORDS)
            if unique_ratio > 0.95 or is_keyword:
                id_candidates.append(col)

        # --- constant columns (only 1 unique value) ---
        constant_cols = [c for c in df.columns if df[c].nunique() <= 1]

        # --- high-missing columns (> 50 %) ---
        high_missing_cols = [
            col for col, info in missing_summary.items() if info['pct'] > 50
        ]

        # --- target hint ---
        target_hint = None
        for col in df.columns:
            if col.lower() in cls._TARGET_KEYWORDS:
                target_hint = col
                break

        # --- class distribution + imbalance (if target is categorical) ---
        class_distribution = None
        imbalance_info     = None
        if target_hint and target_hint in categorical_cols:
            dist = df[target_hint].value_counts()
            class_distribution = {str(k): int(v) for k, v in dist.items()}
            total     = sum(class_distribution.values())
            min_class = min(class_distribution.values())
            minority_pct = round(min_class / total * 100, 2) if total > 0 else 0.0
            imbalance_info = {
                'min_class_pct': minority_pct,
                'is_imbalanced': minority_pct < 10,
            }

        return {
            'rows':               rows,
            'cols':               cols,
            'numeric_columns':    numeric_cols,
            'categorical_columns': categorical_cols,
            'datetime_columns':   datetime_cols,
            'missing_summary':    missing_summary,
            'skewness':           skewness,
            'cardinality':        cardinality,
            'outlier_rates':      outlier_rates,
            'id_candidates':      id_candidates,
            'constant_cols':      constant_cols,
            'high_missing_cols':  high_missing_cols,
            'target_hint':        target_hint,
            'class_distribution': class_distribution,
            'imbalance_info':     imbalance_info,
        }
