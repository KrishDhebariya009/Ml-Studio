"""
explain.py — XAI Blueprint
--------------------------
Routes
------
GET  /explain/<result_id>/importance   Return stored feature importance (fast, from DB)
GET  /explain/<result_id>/features     Return feature names + stats for input-form building
POST /explain/<result_id>/shap         SHAP values for a supplied row
POST /explain/<result_id>/lime         LIME explanation for a supplied row
POST /explain/<result_id>/predict      What-If: predict a custom row without retraining
POST /explain/<result_id>/bias         Bias detection for a chosen sensitive column

All routes are JWT-protected and verify the result belongs to the authenticated user.
"""

import json
import os

import joblib
import numpy as np
import pandas as pd
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from sklearn.model_selection import train_test_split

from ml.explainer import (
    detect_bias,
    get_feature_importance,
    get_lime_explanation,
    get_shap_explanation,
    predict_new_row,
)
from models.database import Experiment, ExperimentResult, PreprocessedDataset, Dataset, db

explain_bp = Blueprint("explain", __name__)


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _abs(rel: str) -> str:
    return os.path.join(current_app.root_path, rel)


def _get_result_and_exp(result_id: int, user_id: int):
    """
    Fetch ExperimentResult + parent Experiment, verify ownership.
    Returns (result, experiment) or raises ValueError.
    """
    result = ExperimentResult.query.get(result_id)
    if not result:
        raise ValueError("Result not found.")
    exp = Experiment.query.filter_by(id=result.experiment_id, user_id=user_id).first()
    if not exp:
        raise ValueError("Result not found.")
    if result.status != "completed":
        raise ValueError("Model has not completed training yet.")
    return result, exp


def _load_model(result: ExperimentResult):
    """Load and return the joblib model from disk."""
    if not result.model_file_path:
        raise ValueError("Model file path not recorded.")
    path = _abs(result.model_file_path)
    if not os.path.exists(path):
        raise ValueError("Model .pkl file not found on disk.")
    return joblib.load(path)


def _load_training_data(exp: Experiment):
    """
    Reconstruct X_train, X_test, y_test and feature_names
    using the same preprocessing logic as trainer.py.
    """
    if exp.source_type == "preprocessed":
        src = PreprocessedDataset.query.get(exp.preprocessed_id)
    else:
        src = Dataset.query.get(exp.dataset_id)

    if not src:
        raise ValueError("Source dataset no longer exists.")

    abs_path = _abs(src.file_path)
    if not os.path.exists(abs_path):
        raise ValueError("Source file not found on disk.")

    ext = os.path.splitext(abs_path)[1].lower()
    df  = pd.read_csv(abs_path) if ext == ".csv" else pd.read_excel(abs_path)

    target_col = exp.target_column

    # For supervised: separate X / y
    if target_col and target_col in df.columns:
        df = df.dropna(subset=[target_col])
        y  = df[target_col]
        X  = df.drop(columns=[target_col])
    else:
        y  = None
        X  = df

    # Mirror trainer.py: numeric only, fill NaN
    X = X.select_dtypes(include=[np.number]).fillna(0)
    feature_names = list(X.columns)

    # Supervised: reproduce the exact same split
    if y is not None and exp.problem_type in ("classification", "regression"):
        # Classification: recover integer labels if scaled
        if exp.problem_type == "classification" and pd.api.types.is_float_dtype(y):
            if y.nunique() <= 50:
                y = y.round().astype(int)

        stratify_col = None
        if exp.stratify and exp.problem_type == "classification":
            if y.value_counts().min() >= 2:
                stratify_col = y

        X_train, X_test, y_train, y_test = train_test_split(
            X, y,
            train_size   = exp.train_size,
            random_state = exp.random_state,
            shuffle      = exp.shuffle,
            stratify     = stratify_col,
        )
        return X_train, X_test, y_test, feature_names

    # Clustering / no target
    return X, X, None, feature_names


def _row_from_body(body: dict, feature_names: list) -> np.ndarray:
    """
    Parse { row: {feature: value, ...} } from request body into
    an ordered numpy array matching feature_names.
    Missing values default to 0.
    """
    row_dict = body.get("row", {})
    return np.array(
        [float(row_dict.get(f, 0.0)) for f in feature_names],
        dtype=float,
    )


# ─────────────────────────────────────────────────────────────────────────────
# GET /explain/<result_id>/importance
# ─────────────────────────────────────────────────────────────────────────────

@explain_bp.route("/explain/<int:result_id>/importance", methods=["GET"])
@jwt_required()
def feature_importance(result_id):
    """
    Returns the feature importance computed at training time (stored in DB).
    If the result pre-dates XAI (no stored data) we recompute it on-the-fly.
    """
    user_id = int(get_jwt_identity())
    try:
        result, exp = _get_result_and_exp(result_id, user_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404

    # Return cached value if available
    if result.feature_importance_json:
        fi = json.loads(result.feature_importance_json)
        return jsonify({"status": "ok", "model_name": result.model_name,
                        "problem_type": exp.problem_type,
                        "feature_importance": fi}), 200

    # Recompute on-the-fly for legacy results
    try:
        model = _load_model(result)
        X_train, _, _, feature_names = _load_training_data(exp)
        fi = get_feature_importance(model, X_train, feature_names)

        # Cache back to DB
        result.feature_importance_json = json.dumps(fi)
        db.session.commit()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"status": "ok", "model_name": result.model_name,
                    "problem_type": exp.problem_type,
                    "feature_importance": fi}), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /explain/<result_id>/features
# ─────────────────────────────────────────────────────────────────────────────

@explain_bp.route("/explain/<int:result_id>/features", methods=["GET"])
@jwt_required()
def feature_info(result_id):
    """
    Returns feature names + per-feature stats from training data.
    Used by the frontend to build What-If / SHAP / LIME input forms.

    Response:
      feature_names : list[str]
      feature_stats : { name: {min, max, mean, median} }
      sample_row    : { name: median_value }   — a sensible default row
      problem_type  : str
    """
    user_id = int(get_jwt_identity())
    try:
        result, exp = _get_result_and_exp(result_id, user_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404

    try:
        X_train, _, _, feature_names = _load_training_data(exp)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    X_arr = X_train.values if hasattr(X_train, 'values') else np.array(X_train)

    stats = {}
    sample_row = {}
    for i, name in enumerate(feature_names):
        col = X_arr[:, i].astype(float)
        med = float(np.median(col))
        stats[name] = {
            "min":    float(np.min(col)),
            "max":    float(np.max(col)),
            "mean":   float(np.mean(col)),
            "median": med,
        }
        sample_row[name] = med

    return jsonify({
        "status":        "ok",
        "feature_names": feature_names,
        "feature_stats": stats,
        "sample_row":    sample_row,
        "problem_type":  exp.problem_type,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# POST /explain/<result_id>/shap
# ─────────────────────────────────────────────────────────────────────────────

@explain_bp.route("/explain/<int:result_id>/shap", methods=["POST"])
@jwt_required()
def shap_explanation(result_id):
    """
    Body: { "row": { "feature_name": value, ... } }

    Returns SHAP values for the given row.
    """
    user_id = int(get_jwt_identity())
    try:
        result, exp = _get_result_and_exp(result_id, user_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404

    if exp.problem_type == "clustering":
        return jsonify({"error": "SHAP is not applicable to clustering models."}), 400

    body = request.get_json(silent=True) or {}

    try:
        model   = _load_model(result)
        X_train, _, _, feature_names = _load_training_data(exp)
        row_arr = _row_from_body(body, feature_names)
        shap_data = get_shap_explanation(model, X_train, row_arr, feature_names, exp.problem_type)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"status": "ok", "model_name": result.model_name,
                    "shap": shap_data}), 200


# ─────────────────────────────────────────────────────────────────────────────
# POST /explain/<result_id>/lime
# ─────────────────────────────────────────────────────────────────────────────

@explain_bp.route("/explain/<int:result_id>/lime", methods=["POST"])
@jwt_required()
def lime_explanation(result_id):
    """
    Body: { "row": { "feature_name": value, ... } }

    Returns LIME explanation for the given row.
    """
    user_id = int(get_jwt_identity())
    try:
        result, exp = _get_result_and_exp(result_id, user_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404

    if exp.problem_type == "clustering":
        return jsonify({"error": "LIME is not applicable to clustering models."}), 400

    body = request.get_json(silent=True) or {}

    try:
        model   = _load_model(result)
        X_train, _, _, feature_names = _load_training_data(exp)
        row_arr = _row_from_body(body, feature_names)
        lime_data = get_lime_explanation(model, X_train, row_arr, feature_names, exp.problem_type)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"status": "ok", "model_name": result.model_name,
                    "lime": lime_data}), 200


# ─────────────────────────────────────────────────────────────────────────────
# POST /explain/<result_id>/predict
# ─────────────────────────────────────────────────────────────────────────────

@explain_bp.route("/explain/<int:result_id>/predict", methods=["POST"])
@jwt_required()
def what_if_predict(result_id):
    """
    What-If Analysis endpoint.
    Body: { "row": { "feature_name": value, ... } }

    Returns prediction + probabilities for the custom row.
    """
    user_id = int(get_jwt_identity())
    try:
        result, exp = _get_result_and_exp(result_id, user_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404

    body = request.get_json(silent=True) or {}

    try:
        model   = _load_model(result)
        _, _, _, feature_names = _load_training_data(exp)
        row_arr  = _row_from_body(body, feature_names)
        pred_data = predict_new_row(model, row_arr, exp.problem_type)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"status": "ok", "model_name": result.model_name,
                    "prediction": pred_data}), 200


# ─────────────────────────────────────────────────────────────────────────────
# POST /explain/<result_id>/bias
# ─────────────────────────────────────────────────────────────────────────────

@explain_bp.route("/explain/<int:result_id>/bias", methods=["POST"])
@jwt_required()
def bias_detection(result_id):
    """
    Body: { "sensitive_col": "column_name" }

    Splits the test set by unique values of sensitive_col and computes
    per-group metrics to surface disparities.

    For continuous columns (> 10 unique values) the column is auto-binned
    into quartiles (Q1 / Q2 / Q3 / Q4).
    """
    user_id = int(get_jwt_identity())
    try:
        result, exp = _get_result_and_exp(result_id, user_id)
    except ValueError as e:
        return jsonify({"error": str(e)}), 404

    if exp.problem_type == "clustering":
        return jsonify({"error": "Bias detection is not applicable to clustering."}), 400

    body = request.get_json(silent=True) or {}
    sensitive_col = (body.get("sensitive_col") or "").strip()
    if not sensitive_col:
        return jsonify({"error": "sensitive_col is required."}), 400

    try:
        model = _load_model(result)
        X_train, X_test, y_test, feature_names = _load_training_data(exp)

        if sensitive_col not in feature_names:
            return jsonify({
                "error": f"'{sensitive_col}' not found in features.",
                "available_features": feature_names,
            }), 400

        col_idx     = feature_names.index(sensitive_col)
        X_test_arr  = X_test.values if hasattr(X_test, 'values') else np.array(X_test)
        col_values  = X_test_arr[:, col_idx]

        # Bin continuous columns into quartile labels
        n_unique = len(np.unique(col_values))
        if n_unique > 10:
            labels_arr, bins = pd.qcut(col_values, q=4, labels=["Q1","Q2","Q3","Q4"],
                                       retbins=True, duplicates="drop")
            group_labels = list(labels_arr.astype(str))
        else:
            group_labels = list(col_values.astype(str))

        bias_data = detect_bias(model, X_test, y_test, group_labels, exp.problem_type)
        bias_data["sensitive_col"] = sensitive_col

    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    return jsonify({"status": "ok", "model_name": result.model_name,
                    "bias": bias_data}), 200
