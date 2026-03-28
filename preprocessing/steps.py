"""
All preprocessing step functions.

Each function signature:
    step_name(df: pd.DataFrame, params: dict) -> (pd.DataFrame, log_entry: dict)

The returned log_entry always has at least: step_name, status, note.
Extra keys (dropped, transformed, …) are allowed per step.
Warnings raised inside a step are collected in log_entry['warnings'] (list).
"""

import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.feature_selection import SelectKBest, VarianceThreshold, f_classif
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import (
    MinMaxScaler, Normalizer, RobustScaler, StandardScaler,
)

# ─────────────────────────────────────────────────────────────────────────────
# helpers
# ─────────────────────────────────────────────────────────────────────────────
# Substrings matched against lower-cased, stripped column names.
# Mirrors DatasetAnalyzer._ID_KEYWORDS — keep both in sync.
_ID_KEYWORDS = {
    # identifiers
    'id', 'key', 'uuid', 'index', 'idx', 'code', 'url',
    'ip', 'hash', 'token', 'session', 'guid', 'ref',
    # datetime / temporal — should not be used as raw features
    'date', 'time', 'datetime', 'timestamp', 'ts', 'created',
    'updated', 'modified', 'joined', 'joindate', 'dob', 'birth',
    'year', 'month', 'day',
}


def _numeric(df: pd.DataFrame, columns=None):
    """Return numeric columns present in df (optionally filtered)."""
    num = df.select_dtypes(include=[np.number]).columns.tolist()
    if columns:
        num = [c for c in columns if c in df.columns and c in num]
    return num


def _categorical(df: pd.DataFrame, columns=None):
    cat = df.select_dtypes(include=['object', 'category']).columns.tolist()
    if columns:
        cat = [c for c in columns if c in df.columns and c in cat]
    return cat


# ─────────────────────────────────────────────────────────────────────────────
# 1. drop_columns
# ─────────────────────────────────────────────────────────────────────────────
def drop_columns(df: pd.DataFrame, params: dict):
    """
    Drop columns by:
      - explicit list          (params['columns'])
      - missing threshold      (params['missing_threshold'], 0.0–1.0)
      - ID-like detection      (params['drop_ids'] = True)
      - constant value cols    (params['drop_constants'] = True)
    """
    log = {'step_name': 'drop_columns', 'status': 'ok',
           'dropped': [], 'note': '', 'warnings': []}
    rows = len(df)
    to_drop = set()

    # explicit
    for col in params.get('columns', []):
        if col in df.columns:
            to_drop.add(col)
        else:
            log['warnings'].append(f"Column '{col}' not found, skipping.")

    # missing threshold
    thr = params.get('missing_threshold')
    if thr is not None:
        for col in df.columns:
            if rows > 0 and df[col].isna().sum() / rows > thr:
                to_drop.add(col)

    # ID-like columns
    if params.get('drop_ids', False):
        for col in df.columns:
            stripped = col.lower().replace('_', '').replace('-', '')
            unique_ratio = df[col].nunique() / rows if rows > 0 else 0
            if unique_ratio > 0.95 or any(kw in stripped for kw in _ID_KEYWORDS):
                to_drop.add(col)

    # constant columns
    if params.get('drop_constants', False):
        for col in df.columns:
            if df[col].nunique() <= 1:
                to_drop.add(col)

    to_drop = [c for c in to_drop if c in df.columns]
    df = df.drop(columns=to_drop)

    log['dropped'] = to_drop
    log['note'] = (f"Dropped {len(to_drop)} columns: {to_drop}"
                   if to_drop else "No columns dropped.")
    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 2. impute
# ─────────────────────────────────────────────────────────────────────────────
def impute(df: pd.DataFrame, params: dict):
    """
    Fill missing values.
      strategy_numeric     : 'mean' | 'median' | 'most_frequent' | 'constant'
      strategy_categorical : 'most_frequent' | 'constant'
      fill_value           : value used when strategy is 'constant'
    """
    log = {'step_name': 'impute', 'status': 'ok',
           'note': '', 'warnings': []}

    s_num  = params.get('strategy_numeric', 'median')
    s_cat  = params.get('strategy_categorical', 'most_frequent')
    fill   = params.get('fill_value', 'missing')

    num_cols = _numeric(df)
    cat_cols = _categorical(df)
    total_imputed = 0

    # numeric
    if num_cols:
        missing_before = int(df[num_cols].isna().sum().sum())
        if missing_before > 0:
            try:
                imp = SimpleImputer(strategy=s_num,
                                    fill_value=0 if s_num == 'constant' else None)
                df[num_cols] = imp.fit_transform(df[num_cols])
                total_imputed += missing_before
            except Exception as e:
                log['warnings'].append(f"Numeric imputation failed: {e}")

    # categorical
    if cat_cols:
        for col in cat_cols:
            n_missing = int(df[col].isna().sum())
            if n_missing == 0:
                continue
            try:
                if s_cat == 'most_frequent':
                    mode = df[col].mode()
                    df[col] = df[col].fillna(mode[0] if len(mode) > 0 else fill)
                else:
                    df[col] = df[col].fillna(fill)
                total_imputed += n_missing
            except Exception as e:
                log['warnings'].append(f"Categorical imputation for '{col}' failed: {e}")

    log['note'] = (f"Imputed {total_imputed} missing values "
                   f"(numeric={s_num}, categorical={s_cat}).")
    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 3. log_transform
# ─────────────────────────────────────────────────────────────────────────────
def log_transform(df: pd.DataFrame, params: dict):
    """
    Apply log1p to numeric columns whose |skewness| > skewness_threshold.
    Negative values are shifted to ≥ 0 before transform.
    """
    log = {'step_name': 'log_transform', 'status': 'ok',
           'transformed': [], 'note': '', 'warnings': []}

    thr     = params.get('skewness_threshold', 1.0)
    columns = params.get('columns')          # optional explicit list
    num_cols = _numeric(df, columns) if columns else _numeric(df)

    transformed = []
    for col in num_cols:
        try:
            skew = float(df[col].skew())
            if abs(skew) > thr:
                min_val = df[col].min()
                if min_val < 0:
                    df[col] = df[col] - min_val   # shift → all ≥ 0
                df[col] = np.log1p(df[col])
                transformed.append(col)
        except Exception as e:
            log['warnings'].append(f"log_transform skipped '{col}': {e}")

    log['transformed'] = transformed
    log['note'] = (f"log1p applied to {len(transformed)} columns: {transformed}."
                   if transformed else "No columns met skewness threshold.")
    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 4. outlier_handling
# ─────────────────────────────────────────────────────────────────────────────
def outlier_handling(df: pd.DataFrame, params: dict):
    """
    Winsorise numeric columns at [lower_pct, upper_pct] percentiles.
    Only acts on columns whose IQR-based outlier rate > outlier_rate_threshold %.
    """
    log = {'step_name': 'outlier_handling', 'status': 'ok',
           'treated': [], 'note': '', 'warnings': []}

    lower_pct   = params.get('lower_pct', 1)
    upper_pct   = params.get('upper_pct', 99)
    rate_thr    = params.get('outlier_rate_threshold', 5)
    columns     = params.get('columns')
    num_cols    = _numeric(df, columns) if columns else _numeric(df)

    treated = []
    for col in num_cols:
        try:
            series = df[col].dropna()
            q1, q3 = series.quantile(0.25), series.quantile(0.75)
            iqr = q3 - q1
            if iqr == 0:
                continue
            outlier_rate = float(
                ((series < q1 - 1.5 * iqr) | (series > q3 + 1.5 * iqr)).sum()
                / len(df) * 100
            )
            if outlier_rate > rate_thr:
                lo = float(np.percentile(series, lower_pct))
                hi = float(np.percentile(series, upper_pct))
                df[col] = df[col].clip(lower=lo, upper=hi)
                treated.append(col)
        except Exception as e:
            log['warnings'].append(f"Winsorize skipped '{col}': {e}")

    log['treated'] = treated
    log['note'] = (
        f"Winsorised {len(treated)} columns at [{lower_pct}th, {upper_pct}th] pct."
        if treated else "No columns required outlier treatment."
    )
    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 5. encode
# ─────────────────────────────────────────────────────────────────────────────
def encode(df: pd.DataFrame, params: dict):
    """
    Encode categorical columns.
      method           : 'auto' | 'onehot' | 'frequency' | 'label' | 'hash'
      onehot_threshold : cardinality ≤ this → onehot  (auto mode)
      freq_threshold   : cardinality ≤ this → freq    (auto mode, else hash)
      hash_dims        : modulo value for hash encoding
      columns          : optional explicit list of columns to encode
    """
    log = {'step_name': 'encode', 'status': 'ok',
           'encoded': {}, 'note': '', 'warnings': []}

    method          = params.get('method', 'auto')
    onehot_thr      = params.get('onehot_threshold', 8)
    freq_thr        = params.get('freq_threshold', 50)
    hash_dims       = params.get('hash_dims', 16)
    columns         = params.get('columns')
    cat_cols        = _categorical(df, columns) if columns else _categorical(df)

    encoded_info = {}
    for col in cat_cols:
        cardinality = int(df[col].nunique())

        # choose method
        if method == 'auto':
            if cardinality <= onehot_thr:
                m = 'onehot'
            elif cardinality <= freq_thr:
                m = 'frequency'
            else:
                m = 'hash'
        else:
            m = method

        try:
            if m == 'onehot':
                dummies = pd.get_dummies(df[col], prefix=col,
                                         drop_first=False, dtype=int)
                # avoid duplicate column names
                existing = set(df.columns) - {col}
                safe_cols = {
                    c: (f"{c}_oh" if c in existing else c)
                    for c in dummies.columns
                }
                dummies = dummies.rename(columns=safe_cols)
                df = pd.concat([df.drop(columns=[col]), dummies], axis=1)
                encoded_info[col] = f"onehot → {dummies.shape[1]} cols"

            elif m == 'frequency':
                freq_map = df[col].value_counts(normalize=True).to_dict()
                df[col] = df[col].map(freq_map).fillna(0.0)
                encoded_info[col] = "frequency"

            elif m == 'label':
                unique_vals = df[col].dropna().unique()
                label_map = {v: i for i, v in enumerate(unique_vals)}
                df[col] = df[col].map(label_map).fillna(-1).astype(int)
                encoded_info[col] = "label"

            elif m == 'hash':
                df[col] = df[col].apply(
                    lambda x: hash(str(x)) % hash_dims if pd.notna(x) else 0
                )
                encoded_info[col] = f"hash(mod {hash_dims})"

        except Exception as e:
            log['warnings'].append(f"Encode failed for '{col}': {e}")

    log['encoded'] = encoded_info
    log['note'] = f"Encoded {len(encoded_info)} categorical columns."
    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 6. scale
# ─────────────────────────────────────────────────────────────────────────────
def scale(df: pd.DataFrame, params: dict):
    """
    Scale numeric columns.
      method  : 'standard' | 'robust' | 'minmax'
      columns : optional explicit list
    """
    log = {'step_name': 'scale', 'status': 'ok',
           'scaled_columns': [], 'note': '', 'warnings': []}

    method  = params.get('method', 'standard')
    columns = params.get('columns')
    num_cols = _numeric(df, columns) if columns else _numeric(df)

    if not num_cols:
        log['note'] = "No numeric columns to scale."
        return df, log

    scalers = {'standard': StandardScaler,
               'robust':   RobustScaler,
               'minmax':   MinMaxScaler}
    if method not in scalers:
        log['status'] = 'warning'
        log['note'] = f"Unknown scale method '{method}'. Skipping."
        log['warnings'].append(log['note'])
        return df, log

    try:
        scaler = scalers[method]()
        df[num_cols] = scaler.fit_transform(df[num_cols])
        log['scaled_columns'] = num_cols
        log['note'] = f"{method} scaling applied to {len(num_cols)} columns."
    except Exception as e:
        log['status'] = 'error'
        log['note'] = f"Scaling failed: {e}"
        log['warnings'].append(log['note'])

    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 7. variance_threshold
# ─────────────────────────────────────────────────────────────────────────────
def variance_threshold(df: pd.DataFrame, params: dict):
    """
    Drop numeric columns with variance < threshold.
    """
    log = {'step_name': 'variance_threshold', 'status': 'ok',
           'dropped': [], 'note': '', 'warnings': []}

    thr = params.get('threshold', 0.01)
    num_cols = _numeric(df)

    if not num_cols:
        log['note'] = "No numeric columns for variance threshold."
        return df, log

    try:
        X = df[num_cols].fillna(0)
        sel = VarianceThreshold(threshold=thr)
        sel.fit(X)
        support = sel.get_support()
        dropped = [c for c, s in zip(num_cols, support) if not s]
        df = df.drop(columns=dropped)
        log['dropped'] = dropped
        log['note'] = (f"Dropped {len(dropped)} low-variance columns "
                       f"(threshold={thr}).")
    except Exception as e:
        log['status'] = 'warning'
        log['warnings'].append(f"Variance threshold failed: {e}")
        log['note'] = "Variance threshold step skipped due to error."

    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 8. feature_selection
# ─────────────────────────────────────────────────────────────────────────────
def feature_selection(df: pd.DataFrame, params: dict):
    """
    Keep top-K numeric features.
      k          : number of features to keep
      target_col : if present → SelectKBest(f_classif); else → top-K by variance
    """
    log = {'step_name': 'feature_selection', 'status': 'ok',
           'selected': [], 'note': '', 'warnings': []}

    k          = params.get('k', 50)
    target_col = params.get('target_col')
    num_cols   = _numeric(df)

    # exclude target from feature list
    if target_col and target_col in num_cols:
        num_cols = [c for c in num_cols if c != target_col]

    if len(num_cols) <= k:
        log['selected'] = num_cols
        log['note'] = (f"Feature count ({len(num_cols)}) ≤ k ({k}). "
                       "No selection needed.")
        return df, log

    non_num = [c for c in df.columns if c not in num_cols]

    # with target → SelectKBest
    if target_col and target_col in df.columns:
        try:
            X = df[num_cols].fillna(0)
            y = df[target_col].fillna(df[target_col].mode()[0])
            actual_k = min(k, len(num_cols))
            sel = SelectKBest(f_classif, k=actual_k)
            sel.fit(X, y)
            selected = [c for c, s in zip(num_cols, sel.get_support()) if s]
            keep = non_num + selected
            if target_col not in keep:
                keep.append(target_col)
            df = df[[c for c in keep if c in df.columns]]
            log['selected'] = selected
            log['note'] = f"SelectKBest kept top {actual_k} of {len(num_cols)} features."
            return df, log
        except Exception as e:
            log['warnings'].append(f"SelectKBest failed ({e}). Falling back to variance.")

    # fallback → top-K by variance
    try:
        variances = df[num_cols].var().sort_values(ascending=False)
        top = variances.head(k).index.tolist()
        df = df[non_num + top]
        log['selected'] = top
        log['note'] = f"Selected top {k} features by variance (no target)."
    except Exception as e:
        log['status'] = 'warning'
        log['warnings'].append(f"Feature selection failed: {e}")
        log['note'] = "Feature selection skipped."

    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 9. dim_reduction  (PCA)
# ─────────────────────────────────────────────────────────────────────────────
def dim_reduction(df: pd.DataFrame, params: dict):
    """
    PCA dimensionality reduction on numeric columns.
      n_components : fixed number of components (overrides variance_pct)
      variance_pct : retain this fraction of variance (e.g. 0.95)
    Non-numeric columns are preserved alongside PCA output.
    """
    log = {'step_name': 'dim_reduction', 'status': 'ok',
           'cols_before': 0, 'cols_after': 0, 'note': '', 'warnings': []}

    n_components = params.get('n_components')
    variance_pct = params.get('variance_pct', 0.95)
    num_cols     = _numeric(df)
    non_num      = [c for c in df.columns if c not in num_cols]

    log['cols_before'] = len(num_cols)

    if len(num_cols) < 2:
        log['note'] = "Not enough numeric columns for PCA (need ≥ 2)."
        return df, log

    X = df[num_cols].fillna(0).values
    max_comp = min(len(num_cols), len(df) - 1, len(df))

    try:
        if n_components is not None:
            n = min(int(n_components), max_comp)
        else:
            # determine components needed to capture variance_pct
            pca_probe = PCA(n_components=max_comp)
            pca_probe.fit(X)
            cum_var = np.cumsum(pca_probe.explained_variance_ratio_)
            n = int(np.searchsorted(cum_var, variance_pct) + 1)
            n = max(1, min(n, max_comp))

        pca = PCA(n_components=n)
        X_pca = pca.fit_transform(X)
        pca_cols = [f'pca_{i + 1}' for i in range(n)]
        pca_df   = pd.DataFrame(X_pca, columns=pca_cols, index=df.index)

        df = pd.concat(
            [df[non_num].reset_index(drop=True),
             pca_df.reset_index(drop=True)],
            axis=1,
        )
        var_kept = round(float(pca.explained_variance_ratio_.sum()) * 100, 2)
        log['cols_after'] = n
        log['note'] = (f"PCA: {len(num_cols)} → {n} components "
                       f"({var_kept}% variance retained).")
    except Exception as e:
        log['status'] = 'warning'
        log['warnings'].append(f"PCA failed: {e}")
        log['note'] = "PCA step skipped due to error."

    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# 10. normalize
# ─────────────────────────────────────────────────────────────────────────────
def normalize(df: pd.DataFrame, params: dict):
    """
    L2 (or L1) row normalization on all numeric columns.
    Useful before distance-based clustering algorithms.
    """
    log = {'step_name': 'normalize', 'status': 'ok',
           'note': '', 'warnings': []}

    norm     = params.get('norm', 'l2')
    num_cols = _numeric(df)

    if not num_cols:
        log['note'] = "No numeric columns to normalize."
        return df, log

    try:
        normalizer = Normalizer(norm=norm)
        df[num_cols] = normalizer.fit_transform(df[num_cols].fillna(0))
        log['note'] = f"{norm.upper()} row normalization applied to {len(num_cols)} columns."
    except Exception as e:
        log['status'] = 'warning'
        log['warnings'].append(f"Normalize failed: {e}")
        log['note'] = "Normalize step skipped."

    return df, log


# ─────────────────────────────────────────────────────────────────────────────
# Registry  (step_name → function)
# ─────────────────────────────────────────────────────────────────────────────
STEP_REGISTRY = {
    'drop_columns':       drop_columns,
    'impute':             impute,
    'log_transform':      log_transform,
    'outlier_handling':   outlier_handling,
    'encode':             encode,
    'scale':              scale,
    'variance_threshold': variance_threshold,
    'feature_selection':  feature_selection,
    'dim_reduction':      dim_reduction,
    'normalize':          normalize,
}

# Static parameter catalog — returned by GET /preprocess/steps
STEPS_CATALOG = [
    {
        'step_name':   'drop_columns',
        'description': 'Drop columns by name, missing threshold, ID detection, or constant value.',
        'params': {
            'columns':           {'type': 'list[str]', 'default': [],    'description': 'Explicit column names to drop.'},
            'missing_threshold': {'type': 'float',     'default': 0.5,   'description': 'Drop cols where missing% > this (0.0–1.0).'},
            'drop_ids':          {'type': 'bool',      'default': True,   'description': 'Auto-drop likely ID columns.'},
            'drop_constants':    {'type': 'bool',      'default': True,   'description': 'Drop single-value columns.'},
        },
    },
    {
        'step_name':   'impute',
        'description': 'Fill missing values; numeric and categorical handled separately.',
        'params': {
            'strategy_numeric':     {'type': 'str', 'default': 'median',        'options': ['mean', 'median', 'most_frequent', 'constant']},
            'strategy_categorical': {'type': 'str', 'default': 'most_frequent', 'options': ['most_frequent', 'constant']},
            'fill_value':           {'type': 'str', 'default': 'missing',        'description': 'Value used when strategy=constant.'},
        },
    },
    {
        'step_name':   'log_transform',
        'description': 'Apply log1p to skewed numeric columns (|skew| > threshold).',
        'params': {
            'skewness_threshold': {'type': 'float',     'default': 1.0, 'description': 'Minimum |skewness| to trigger transform.'},
            'columns':            {'type': 'list[str]', 'default': None, 'description': 'Optional explicit list; otherwise all numeric.'},
        },
    },
    {
        'step_name':   'outlier_handling',
        'description': 'Winsorise numeric columns at given percentiles.',
        'params': {
            'lower_pct':              {'type': 'int',   'default': 1,  'description': 'Lower clip percentile.'},
            'upper_pct':              {'type': 'int',   'default': 99, 'description': 'Upper clip percentile.'},
            'outlier_rate_threshold': {'type': 'float', 'default': 5,  'description': 'Only winsorise if IQR-outlier rate > this %.'},
            'columns':                {'type': 'list[str]', 'default': None},
        },
    },
    {
        'step_name':   'encode',
        'description': 'Encode categorical columns (auto selects method by cardinality).',
        'params': {
            'method':           {'type': 'str',   'default': 'auto', 'options': ['auto', 'onehot', 'frequency', 'label', 'hash']},
            'onehot_threshold': {'type': 'int',   'default': 8,      'description': 'Cardinality ≤ this → onehot (auto mode).'},
            'freq_threshold':   {'type': 'int',   'default': 50,     'description': 'Cardinality ≤ this → frequency (auto mode).'},
            'hash_dims':        {'type': 'int',   'default': 16,     'description': 'Modulo for hash encoding.'},
            'columns':          {'type': 'list[str]', 'default': None},
        },
    },
    {
        'step_name':   'scale',
        'description': 'Normalise numeric column ranges.',
        'params': {
            'method':  {'type': 'str',       'default': 'standard', 'options': ['standard', 'robust', 'minmax']},
            'columns': {'type': 'list[str]', 'default': None},
        },
    },
    {
        'step_name':   'variance_threshold',
        'description': 'Remove numeric features with variance below threshold.',
        'params': {
            'threshold': {'type': 'float', 'default': 0.01},
        },
    },
    {
        'step_name':   'feature_selection',
        'description': 'Keep top-K features by SelectKBest (with target) or variance (without).',
        'params': {
            'k':          {'type': 'int', 'default': 50,   'description': 'Number of features to keep.'},
            'target_col': {'type': 'str', 'default': None, 'description': 'Target column name for supervised selection.'},
        },
    },
    {
        'step_name':   'dim_reduction',
        'description': 'PCA dimensionality reduction on numeric columns.',
        'params': {
            'n_components': {'type': 'int',   'default': None, 'description': 'Fixed component count (overrides variance_pct).'},
            'variance_pct': {'type': 'float', 'default': 0.95, 'description': 'Retain this fraction of variance.'},
        },
    },
    {
        'step_name':   'normalize',
        'description': 'L2/L1 row normalization (useful before clustering).',
        'params': {
            'norm': {'type': 'str', 'default': 'l2', 'options': ['l1', 'l2', 'max']},
        },
    },
]
