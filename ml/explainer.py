"""
ml/explainer.py
---------------
Unified XAI (Explainable AI) engine for ML Studio.

All public functions receive pre-processed data (same numeric format the
model was trained on) and return plain Python dicts — safe for json.dumps.

Public API
----------
  get_feature_importance(model, X_train, feature_names)
  get_shap_explanation(model, X_background, X_row, feature_names, problem_type)
  get_lime_explanation(model, X_train, X_row, feature_names, problem_type)
  predict_new_row(model, row_array, problem_type)
  detect_bias(model, X_test, y_test, group_labels, problem_type)
"""

import numpy as np
from sklearn.inspection import permutation_importance as sklearn_perm_importance


# ─────────────────────────────────────────────────────────────────────────────
# TREE / LINEAR model type sets (used to pick best SHAP explainer)
# ─────────────────────────────────────────────────────────────────────────────

_TREE_TYPES = {
    'RandomForestClassifier', 'RandomForestRegressor',
    'DecisionTreeClassifier', 'DecisionTreeRegressor',
    'ExtraTreesClassifier',   'ExtraTreesRegressor',
    'GradientBoostingClassifier', 'GradientBoostingRegressor',
    'XGBClassifier', 'XGBRegressor',
}

_LINEAR_TYPES = {
    'LinearRegression', 'Ridge', 'Lasso', 'ElasticNet',
    'LogisticRegression', 'SGDClassifier', 'SGDRegressor',
}


# ─────────────────────────────────────────────────────────────────────────────
# Helper: safe numpy → Python float
# ─────────────────────────────────────────────────────────────────────────────

def _f(v):
    try:
        return float(v)
    except Exception:
        return 0.0


# ─────────────────────────────────────────────────────────────────────────────
# 1. Feature Importance (global)
# ─────────────────────────────────────────────────────────────────────────────

def get_feature_importance(model, X_train, feature_names: list) -> dict:
    """
    Returns global feature importance sorted by absolute value (descending).

    Strategy (priority order):
      1. Native tree importance  — model.feature_importances_
      2. Linear coefficients     — model.coef_  (absolute value)
      3. Permutation importance  — model-agnostic, uses a random proxy
    """
    try:
        if hasattr(model, 'feature_importances_'):
            importances = np.array(model.feature_importances_, dtype=float)
            fi_type = 'tree_importance'

        elif hasattr(model, 'coef_'):
            coef = np.array(model.coef_)
            if coef.ndim > 1:
                # Multi-class logistic → mean |coef| across classes
                importances = np.abs(coef).mean(axis=0)
            else:
                importances = np.abs(coef.flatten())
            fi_type = 'coefficient'

        else:
            # Model-agnostic: permutation importance on a small sample
            X_arr = X_train.values if hasattr(X_train, 'values') else np.array(X_train)
            n = min(300, len(X_arr))
            idx = np.random.RandomState(42).choice(len(X_arr), n, replace=False)
            X_s = X_arr[idx]
            y_proxy = model.predict(X_s)          # use model's own preds as proxy

            result = sklearn_perm_importance(
                model, X_s, y_proxy, n_repeats=5, random_state=42
            )
            importances = result.importances_mean
            fi_type = 'permutation'

        features = [
            {'name': name, 'importance': _f(imp)}
            for name, imp in zip(feature_names, importances)
        ]
        # Sort descending by absolute importance
        features.sort(key=lambda x: abs(x['importance']), reverse=True)

        return {'type': fi_type, 'features': features}

    except Exception as exc:
        return {'type': 'unavailable', 'error': str(exc), 'features': []}


# ─────────────────────────────────────────────────────────────────────────────
# 2. SHAP Explanation (per-row)
# ─────────────────────────────────────────────────────────────────────────────

def get_shap_explanation(model, X_background, X_row: np.ndarray,
                         feature_names: list, problem_type: str) -> dict:
    """
    Returns SHAP values for a single row.

    Auto-selects:
      - TreeExplainer  for tree/boosting models (fast)
      - LinearExplainer for linear models (fast)
      - KernelExplainer for everything else (slow, uses k-means background)

    Returns dict with:
      base_value  : float  — model average (E[f(x)])
      prediction  : float  — base_value + sum(shap_values)
      features    : list of {name, value, shap}
    """
    try:
        import shap
    except ImportError:
        return {'error': 'SHAP library not installed.', 'features': []}

    try:
        # Convert to numpy
        X_bg = X_background.values if hasattr(X_background, 'values') else np.array(X_background, dtype=float)
        X_r  = np.array(X_row, dtype=float).reshape(1, -1)

        # Cap background at 100 rows for speed
        if len(X_bg) > 100:
            rng = np.random.RandomState(42)
            X_bg = X_bg[rng.choice(len(X_bg), 100, replace=False)]

        model_type = type(model).__name__

        if model_type in _TREE_TYPES:
            explainer   = shap.TreeExplainer(model)
            shap_vals   = explainer.shap_values(X_r)
            base_val    = explainer.expected_value

        elif model_type in _LINEAR_TYPES:
            explainer   = shap.LinearExplainer(model, X_bg)
            shap_vals   = explainer.shap_values(X_r)
            base_val    = explainer.expected_value

        else:
            # KernelExplainer — model-agnostic
            if problem_type == 'classification' and hasattr(model, 'predict_proba'):
                pred_fn = model.predict_proba
            else:
                pred_fn = model.predict

            k = min(10, len(X_bg))
            bg_summary  = shap.kmeans(X_bg, k)
            explainer   = shap.KernelExplainer(pred_fn, bg_summary)
            shap_vals   = explainer.shap_values(X_r, nsamples=50, silent=True)
            base_val    = explainer.expected_value

        # Normalise to 1-D: for binary classification take positive class
        if isinstance(shap_vals, list):
            sv = np.array(shap_vals[-1]).flatten()
            bv = _f(base_val[-1]) if hasattr(base_val, '__len__') else _f(base_val)
        else:
            sv = np.array(shap_vals).flatten()
            bv = _f(base_val[0]) if hasattr(base_val, '__len__') else _f(base_val)

        row_vals = X_r.flatten()

        return {
            'base_value': bv,
            'prediction': bv + float(sv.sum()),
            'features': [
                {'name': feature_names[i], 'value': _f(row_vals[i]), 'shap': _f(sv[i])}
                for i in range(len(feature_names))
            ],
        }

    except Exception as exc:
        return {'error': f'SHAP failed: {exc}', 'features': []}


# ─────────────────────────────────────────────────────────────────────────────
# 3. LIME Explanation (per-row)
# ─────────────────────────────────────────────────────────────────────────────

def get_lime_explanation(model, X_train, X_row: np.ndarray,
                         feature_names: list, problem_type: str) -> dict:
    """
    Returns LIME explanation for a single row.

    Returns dict with:
      prediction      : float
      predicted_class : int | None
      features        : list of {name, contribution}
    """
    try:
        from lime import lime_tabular
    except ImportError:
        return {'error': 'LIME library not installed.', 'features': []}

    try:
        X_tr  = X_train.values if hasattr(X_train, 'values') else np.array(X_train, dtype=float)
        X_r   = np.array(X_row, dtype=float).flatten()

        if problem_type == 'classification':
            mode = 'classification'
            if hasattr(model, 'predict_proba'):
                pred_fn = model.predict_proba
            else:
                # Wrap predict into a fake proba (binary)
                def pred_fn(x):
                    preds = model.predict(x).reshape(-1, 1)
                    return np.hstack([1 - preds, preds])
        else:
            mode = 'regression'
            pred_fn = model.predict

        explainer = lime_tabular.LimeTabularExplainer(
            training_data=X_tr,
            feature_names=feature_names,
            mode=mode,
            random_state=42,
            verbose=False,
        )

        n_feats = min(12, len(feature_names))
        exp = explainer.explain_instance(X_r, pred_fn, num_features=n_feats)

        # Get raw prediction
        if mode == 'classification':
            proba = pred_fn(X_r.reshape(1, -1))[0]
            prediction     = _f(np.max(proba))
            predicted_class = int(np.argmax(proba))
        else:
            prediction      = _f(pred_fn(X_r.reshape(1, -1))[0])
            predicted_class = None

        return {
            'prediction':      prediction,
            'predicted_class': predicted_class,
            'features': [
                {'name': feat, 'contribution': _f(contrib)}
                for feat, contrib in exp.as_list()
            ],
        }

    except Exception as exc:
        return {'error': f'LIME failed: {exc}', 'features': []}


# ─────────────────────────────────────────────────────────────────────────────
# 4. What-If Prediction
# ─────────────────────────────────────────────────────────────────────────────

def predict_new_row(model, row_array: np.ndarray, problem_type: str) -> dict:
    """
    Run inference on a single custom row.
    Returns prediction + class probabilities (classification only).
    """
    try:
        X = np.array(row_array, dtype=float).reshape(1, -1)
        raw = model.predict(X)[0]
        result = {'prediction': _f(raw)}

        if problem_type == 'classification' and hasattr(model, 'predict_proba'):
            proba = model.predict_proba(X)[0]
            result['probabilities'] = {str(i): _f(p) for i, p in enumerate(proba)}
            result['confidence']    = _f(max(proba))

        return result

    except Exception as exc:
        return {'error': str(exc)}


# ─────────────────────────────────────────────────────────────────────────────
# 5. Bias Detection
# ─────────────────────────────────────────────────────────────────────────────

def detect_bias(model, X_test, y_test, group_labels: list, problem_type: str) -> dict:
    """
    Computes per-group metrics to surface model bias.

    group_labels: 1-D array-like aligned with X_test rows
                  (e.g. ['male','male','female', ...])
                  For continuous columns the caller should pre-bin into quartiles.

    Returns:
      groups    : {group_name: {count, accuracy/r2_score, f1_score/rmse}}
      disparity : max metric gap between any two groups
    """
    from sklearn.metrics import (
        accuracy_score, f1_score,
        mean_squared_error, r2_score,
    )
    try:
        X_arr  = X_test.values  if hasattr(X_test,  'values') else np.array(X_test,  dtype=float)
        y_arr  = np.array(y_test)
        groups = np.array(group_labels)

        y_pred = model.predict(X_arr)

        group_metrics = {}
        for grp in np.unique(groups):
            mask  = groups == grp
            count = int(mask.sum())
            if count < 2:
                continue
            yg  = y_arr[mask]
            ypg = y_pred[mask]

            if problem_type == 'classification':
                group_metrics[str(grp)] = {
                    'count':    count,
                    'accuracy': _f(accuracy_score(yg, ypg)),
                    'f1_score': _f(f1_score(yg, ypg, average='weighted', zero_division=0)),
                }
            else:
                group_metrics[str(grp)] = {
                    'count':    count,
                    'r2_score': _f(r2_score(yg, ypg)),
                    'rmse':     _f(np.sqrt(mean_squared_error(yg, ypg))),
                }

        # Compute disparity (max − min across groups)
        if not group_metrics:
            return {'error': 'Not enough samples per group.', 'groups': {}}

        if problem_type == 'classification':
            accs = [v['accuracy'] for v in group_metrics.values()]
            f1s  = [v['f1_score']  for v in group_metrics.values()]
            disparity = {
                'accuracy': _f(max(accs) - min(accs)),
                'f1_score': _f(max(f1s)  - min(f1s)),
            }
        else:
            r2s   = [v['r2_score'] for v in group_metrics.values()]
            rmses = [v['rmse']      for v in group_metrics.values()]
            disparity = {
                'r2_score': _f(max(r2s)   - min(r2s)),
                'rmse':     _f(max(rmses) - min(rmses)),
            }

        return {
            'groups':        group_metrics,
            'disparity':     disparity,
            'total_samples': len(y_arr),
        }

    except Exception as exc:
        return {'error': str(exc), 'groups': {}}
