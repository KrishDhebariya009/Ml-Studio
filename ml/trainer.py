"""
ml/trainer.py
-------------
Training orchestration.  Receives a plain-dict experiment context so it
stays completely independent of Flask / SQLAlchemy sessions.

Two public functions:
  run_supervised(ctx, results_dir)  → list[dict]   (classification + regression)
  run_clustering(ctx, results_dir)  → list[dict]   (clustering)

Each dict in the returned list:
  {
    "model_name":      str,
    "status":          "completed" | "failed",
    "metrics":         dict,
    "model_file_path": str | None,   # relative path  saved_models/<uid>/<eid>/<name>.pkl
    "training_time":   float | None, # seconds
    "error_message":   str | None,
  }
"""

import os
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

from .model_registry import get_model
from .metrics import (
    compute_classification_metrics,
    compute_regression_metrics,
    compute_clustering_metrics,
)
from .explainer import get_feature_importance


# ── Internal helpers ──────────────────────────────────────────────────────────

def _load_df(file_path: str) -> pd.DataFrame:
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".csv":
        return pd.read_csv(file_path)
    if ext in (".xls", ".xlsx"):
        return pd.read_excel(file_path)
    raise ValueError(f"Unsupported file extension: '{ext}'. Expected .csv / .xls / .xlsx")


def _rel_path(user_id, experiment_id, model_fname) -> str:
    return (
        f"saved_models/{user_id}/{experiment_id}/{model_fname}"
    )


def _save_model(model, results_dir: str, model_name: str) -> str:
    """Persist model to disk. Returns absolute path."""
    os.makedirs(results_dir, exist_ok=True)
    abs_path = os.path.join(results_dir, f"{model_name}.pkl")
    joblib.dump(model, abs_path)
    return abs_path


# ── Supervised (classification + regression) ──────────────────────────────────

def run_supervised(ctx: dict, results_dir: str) -> list:
    """
    ctx keys expected:
      user_id, experiment_id, file_path, problem_type,
      target_column, train_size, random_state, shuffle,
      stratify, selected_models
    """
    # ── Load data ─────────────────────────────────────────────────────────────
    df = _load_df(ctx["file_path"])

    target_col = ctx["target_column"]
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' not found in dataset. "
                         f"Available columns: {list(df.columns)}")

    # Drop rows where target is missing
    df = df.dropna(subset=[target_col])
    if len(df) < 10:
        raise ValueError(f"Too few rows ({len(df)}) after dropping NaN targets. "
                         "Need at least 10 samples.")

    y = df[target_col]
    X = df.drop(columns=[target_col])

    # ── Resolve problem_type early (needed below) ─────────────────────────────
    problem_type = ctx["problem_type"]
    train_size   = float(ctx.get("train_size",   0.8))
    random_state = int(ctx.get("random_state",   42))
    shuffle      = bool(ctx.get("shuffle",        True))
    do_stratify  = bool(ctx.get("stratify",       False))

    # ── Classification: recover integer labels if target was scaled ───────────
    # (e.g. loyalty_member 0/1 → StandardScaler → -1.004/0.995 floats)
    if problem_type == "classification" and pd.api.types.is_float_dtype(y):
        n_unique = y.nunique()
        if n_unique <= 50:
            # Round back to nearest integer to recover original class labels
            y = y.round().astype(int)
        else:
            raise ValueError(
                f"Target column '{target_col}' has {n_unique} unique continuous float values. "
                "For classification the target must have discrete class labels. "
                "Likely cause: the target column was included in the scale step during preprocessing. "
                "Fix: exclude the target column from 'scale' in your pipeline, "
                "or set problem_type to 'regression' if this is a numeric prediction task."
            )

    # Keep only numeric features; fill remaining NaN with 0
    X = X.select_dtypes(include=[np.number]).fillna(0)

    if X.shape[1] == 0:
        raise ValueError(
            "No numeric feature columns found after removing the target. "
            "Apply preprocessing (encode categoricals) before running training."
        )

    # ── Train / test split ────────────────────────────────────────────────────

    stratify_col = None
    if do_stratify and problem_type == "classification":
        # Stratify only if every class has ≥ 2 samples
        vc = y.value_counts()
        if vc.min() >= 2:
            stratify_col = y
        # else silently fall back to non-stratified

    X_train, X_test, y_train, y_test = train_test_split(
        X, y,
        train_size   = train_size,
        random_state = random_state,
        shuffle      = shuffle,
        stratify     = stratify_col,
    )

    # ── Train each model ──────────────────────────────────────────────────────
    results = []

    for model_name in ctx["selected_models"]:
        entry = {
            "model_name":           model_name,
            "status":               "failed",
            "metrics":              {},
            "feature_importance":   None,
            "model_file_path":      None,
            "training_time":        None,
            "error_message":        None,
        }

        try:
            model = get_model(problem_type, model_name)

            t0 = time.perf_counter()
            model.fit(X_train, y_train)
            elapsed = round(time.perf_counter() - t0, 4)

            y_pred = model.predict(X_test)

            if problem_type == "classification":
                y_prob = None
                if hasattr(model, "predict_proba"):
                    try:
                        y_prob = model.predict_proba(X_test)
                    except Exception:
                        pass
                metrics = compute_classification_metrics(
                    y_test.values, y_pred, y_prob
                )
            else:
                metrics = compute_regression_metrics(y_test.values, y_pred)

            # Compute feature importance (never raises — returns {type, features})
            feature_importance = get_feature_importance(
                model, X_train, list(X_train.columns)
            )

            # Save .pkl
            _save_model(model, results_dir, model_name)
            rel = _rel_path(ctx["user_id"], ctx["experiment_id"], f"{model_name}.pkl")

            entry.update({
                "status":             "completed",
                "metrics":            metrics,
                "feature_importance": feature_importance,
                "model_file_path":    rel,
                "training_time":      elapsed,
            })

        except Exception as exc:
            entry["error_message"] = str(exc)

        results.append(entry)

    return results


# ── Clustering ────────────────────────────────────────────────────────────────

def run_clustering(ctx: dict, results_dir: str) -> list:
    """
    ctx keys expected:
      user_id, experiment_id, file_path, target_column (optional, dropped),
      selected_models
    """
    df = _load_df(ctx["file_path"])

    # Clustering is unsupervised — drop target if it crept in
    target_col = ctx.get("target_column")
    if target_col and target_col in df.columns:
        df = df.drop(columns=[target_col])

    X = df.select_dtypes(include=[np.number]).fillna(0)

    if X.shape[1] == 0:
        raise ValueError(
            "No numeric feature columns found. "
            "Apply preprocessing (encode categoricals) before clustering."
        )
    if len(X) < 5:
        raise ValueError(f"Too few samples ({len(X)}) for clustering. Need at least 5.")

    X_arr = X.values
    results = []

    for model_name in ctx["selected_models"]:
        entry = {
            "model_name":      model_name,
            "status":          "failed",
            "metrics":         {},
            "model_file_path": None,
            "training_time":   None,
            "error_message":   None,
        }

        try:
            model = get_model("clustering", model_name)

            t0 = time.perf_counter()

            # GaussianMixture uses predict after fit; others support fit_predict
            if hasattr(model, "fit_predict"):
                labels = model.fit_predict(X_arr)
            else:
                model.fit(X_arr)
                labels = model.predict(X_arr)

            elapsed = round(time.perf_counter() - t0, 4)

            metrics = compute_clustering_metrics(X_arr, labels, model)

            _save_model(model, results_dir, model_name)
            rel = _rel_path(ctx["user_id"], ctx["experiment_id"], f"{model_name}.pkl")

            entry.update({
                "status":          "completed",
                "metrics":         metrics,
                "model_file_path": rel,
                "training_time":   elapsed,
            })

        except Exception as exc:
            entry["error_message"] = str(exc)

        results.append(entry)

    return results
