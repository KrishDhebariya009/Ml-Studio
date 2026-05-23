"""
experiments.py — Experiments & Dashboard blueprint

Routes
------
GET    /models/available                        list compatible models (+ ?problem_type= filter)
POST   /experiments                             create an experiment
GET    /experiments/                            list all experiments for auth user
GET    /experiments/<id>                        full detail + all results
DELETE /experiments/<id>                        delete experiment, results, .pkl files
POST   /experiments/<id>/run                    trigger training (synchronous)
GET    /experiments/<id>/status                 quick status check
GET    /experiments/<id>/results                all model results
GET    /experiments/<id>/results/best           best model by primary metric
GET    /experiments/<id>/results/compare        side-by-side metric table
GET    /experiments/<id>/download/<model_name>  download trained .pkl file
GET    /dashboard                               summary stats + recent activity
"""

import json
import os
from datetime import datetime

from flask import Blueprint, jsonify, request, send_file, current_app
from flask_jwt_extended import get_jwt_identity, jwt_required
from sqlalchemy import func

from ml.model_registry import MODEL_REGISTRY, list_models
from ml.trainer import run_clustering, run_supervised
from models.database import (
    Dataset,
    Experiment,
    ExperimentResult,
    PreprocessedDataset,
    db,
)

experiments_bp = Blueprint("experiments", __name__)


# ── Utility ───────────────────────────────────────────────────────────────────

def _abs(rel_path: str) -> str:
    """Convert a relative path (stored in DB) to absolute disk path."""
    return os.path.join(current_app.root_path, rel_path)


# Primary metric used to rank models (higher = better for all three)
_PRIMARY_METRIC = {
    "classification": ("f1_score",         True),
    "regression":     ("r2_score",          True),
    "clustering":     ("silhouette_score",  True),
}


# ─────────────────────────────────────────────────────────────────────────────
# GET /models/available?problem_type=<classification|regression|clustering>
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/models/available", methods=["GET"])
@jwt_required()
def available_models():
    """
    Without ?problem_type returns catalog for all three task types.
    With ?problem_type returns only the matching list.
    """
    pt = request.args.get("problem_type", "").strip().lower() or None
    try:
        catalog = list_models(pt)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"status": "ok", "models": catalog}), 200


# ─────────────────────────────────────────────────────────────────────────────
# POST /experiments
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments", methods=["POST"])
@jwt_required()
def create_experiment():
    """
    Required body fields:
      preprocessed_id  int
      name             str
      problem_type     "classification" | "regression" | "clustering"
      selected_models  list[str]

    Optional:
      target_column  str   (required for classification / regression)
      train_size     float (0.5–0.95, default 0.8)
      random_state   int   (default 42)
      shuffle        bool  (default true)
      stratify       bool  (default false; classification only)
    """
    user_id = int(get_jwt_identity())
    body    = request.get_json(silent=True) or {}

    preprocessed_id = body.get("preprocessed_id")
    dataset_id      = body.get("dataset_id")          # direct (already-clean) dataset
    name            = (body.get("name") or "").strip()
    problem_type    = (body.get("problem_type") or "").strip().lower()
    target_column   = (body.get("target_column") or "").strip() or None
    train_size      = body.get("train_size", 0.8)
    random_state    = body.get("random_state", 42)
    shuffle         = body.get("shuffle", True)
    stratify        = body.get("stratify", False)
    selected_models = body.get("selected_models", [])

    # ── Validation ────────────────────────────────────────────────────────────
    errors = []

    if not preprocessed_id and not dataset_id:
        errors.append("preprocessed_id or dataset_id is required.")
    if preprocessed_id and dataset_id:
        errors.append("Provide preprocessed_id OR dataset_id, not both.")
    if not name:
        errors.append("name is required.")
    if problem_type not in ("classification", "regression", "clustering"):
        errors.append("problem_type must be 'classification', 'regression', or 'clustering'.")
    if problem_type in ("classification", "regression") and not target_column:
        errors.append("target_column is required for classification and regression.")
    if not selected_models or not isinstance(selected_models, list):
        errors.append("selected_models must be a non-empty list.")
    try:
        train_size = float(train_size)
        if not (0.5 <= train_size <= 0.95):
            errors.append("train_size must be between 0.5 and 0.95.")
    except (TypeError, ValueError):
        errors.append("train_size must be a number between 0.5 and 0.95.")

    if errors:
        return jsonify({"error": errors}), 400

    # Validate model names against registry
    registry = MODEL_REGISTRY.get(problem_type, {})
    invalid  = [m for m in selected_models if m not in registry]
    if invalid:
        return jsonify({
            "error": f"Unknown model(s) for '{problem_type}': {invalid}",
            "available": list(registry.keys()),
        }), 400

    # ── Resolve + verify the data source ──────────────────────────────────────
    if preprocessed_id:
        pre = PreprocessedDataset.query.filter_by(id=int(preprocessed_id), user_id=user_id).first()
        if not pre:
            return jsonify({"error": "Preprocessed dataset not found."}), 404
        source_type     = "preprocessed"
        exp_pre_id      = int(preprocessed_id)
        exp_dataset_id  = None
    else:
        from models.database import Dataset
        ds = Dataset.query.filter_by(id=int(dataset_id), user_id=user_id).first()
        if not ds:
            return jsonify({"error": "Dataset not found."}), 404
        source_type     = "dataset"
        exp_pre_id      = None
        exp_dataset_id  = int(dataset_id)

    exp = Experiment(
        user_id              = user_id,
        preprocessed_id      = exp_pre_id,
        dataset_id           = exp_dataset_id,
        source_type          = source_type,
        name                 = name,
        problem_type         = problem_type,
        target_column        = target_column,
        train_size           = train_size,
        random_state         = int(random_state),
        shuffle              = bool(shuffle),
        stratify             = bool(stratify),
        selected_models_json = json.dumps(selected_models),
        status               = "created",
        updated_at           = datetime.utcnow(),
    )

    try:
        db.session.add(exp)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": f"Failed to create experiment: {exc}"}), 500

    return jsonify({"status": "ok", "experiment_id": exp.id, "experiment": exp.to_dict()}), 201


# ─────────────────────────────────────────────────────────────────────────────
# GET /experiments/
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/", methods=["GET"])
@jwt_required()
def list_experiments():
    user_id = int(get_jwt_identity())
    exps    = (Experiment.query
               .filter_by(user_id=user_id)
               .order_by(Experiment.created_at.desc())
               .all())
    return jsonify({
        "status":      "ok",
        "total":       len(exps),
        "experiments": [e.to_dict() for e in exps],
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /experiments/<id>
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/<int:exp_id>", methods=["GET"])
@jwt_required()
def get_experiment(exp_id):
    user_id = int(get_jwt_identity())
    exp     = Experiment.query.filter_by(id=exp_id, user_id=user_id).first()
    if not exp:
        return jsonify({"error": "Experiment not found."}), 404

    data            = exp.to_dict()
    data["results"] = [r.to_dict() for r in exp.results]
    return jsonify(data), 200


# ─────────────────────────────────────────────────────────────────────────────
# DELETE /experiments/<id>
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/<int:exp_id>", methods=["DELETE"])
@jwt_required()
def delete_experiment(exp_id):
    user_id = int(get_jwt_identity())
    exp     = Experiment.query.filter_by(id=exp_id, user_id=user_id).first()
    if not exp:
        return jsonify({"error": "Experiment not found."}), 404

    # Remove model files from disk before DB delete
    for r in exp.results:
        if r.model_file_path:
            fpath = _abs(r.model_file_path)
            if os.path.exists(fpath):
                os.remove(fpath)

    # Remove experiment folder if it is now empty
    exp_dir = _abs(os.path.join("saved_models", str(user_id), str(exp_id)))
    if os.path.isdir(exp_dir):
        try:
            os.rmdir(exp_dir)
        except OSError:
            pass  # not empty — leave it

    # cascade='all, delete-orphan' on Experiment.results handles DB rows
    db.session.delete(exp)
    db.session.commit()
    return jsonify({"status": "ok", "message": f"Experiment '{exp.name}' deleted."}), 200


# ─────────────────────────────────────────────────────────────────────────────
# POST /experiments/<id>/run
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/<int:exp_id>/run", methods=["POST"])
@jwt_required()
def run_experiment(exp_id):
    """
    Triggers synchronous training.
    Re-running a completed / failed experiment cleans up old results first.
    Returns the full results list on completion.
    """
    user_id = int(get_jwt_identity())
    exp     = Experiment.query.filter_by(id=exp_id, user_id=user_id).first()
    if not exp:
        return jsonify({"error": "Experiment not found."}), 404

    if exp.status == "running":
        return jsonify({"error": "Experiment is already running."}), 409

    # ── Clean up previous results if re-running ───────────────────────────────
    for r in list(exp.results):           # list() so we can mutate during iteration
        if r.model_file_path:
            fpath = _abs(r.model_file_path)
            if os.path.exists(fpath):
                os.remove(fpath)
        db.session.delete(r)

    exp.status        = "running"
    exp.error_message = None
    exp.updated_at    = datetime.utcnow()
    db.session.commit()

    # ── Resolve data file based on source_type ────────────────────────────────
    if exp.source_type == "dataset":
        from models.database import Dataset
        src = Dataset.query.get(exp.dataset_id)
        src_label = f"Dataset id={exp.dataset_id}"
    else:
        src = PreprocessedDataset.query.get(exp.preprocessed_id)
        src_label = f"Preprocessed dataset id={exp.preprocessed_id}"

    if not src:
        exp.status        = "failed"
        exp.error_message = f"{src_label} no longer exists in the database."
        exp.updated_at    = datetime.utcnow()
        db.session.commit()
        return jsonify({"error": exp.error_message}), 404

    abs_file = _abs(src.file_path)
    if not os.path.exists(abs_file):
        exp.status        = "failed"
        exp.error_message = f"{src_label} file not found on disk: {src.file_path}"
        exp.updated_at    = datetime.utcnow()
        db.session.commit()
        return jsonify({"error": exp.error_message}), 404

    # ── Build trainer context ─────────────────────────────────────────────────
    ctx = {
        "user_id":        user_id,
        "experiment_id":  exp_id,
        "file_path":      abs_file,
        "problem_type":   exp.problem_type,
        "target_column":  exp.target_column,
        "train_size":     exp.train_size,
        "random_state":   exp.random_state,
        "shuffle":        exp.shuffle,
        "stratify":       exp.stratify,
        "selected_models": json.loads(exp.selected_models_json),
    }

    results_dir = _abs(os.path.join("saved_models", str(user_id), str(exp_id)))

    # ── Run training ──────────────────────────────────────────────────────────
    try:
        if exp.problem_type in ("classification", "regression"):
            model_results = run_supervised(ctx, results_dir)
        else:
            model_results = run_clustering(ctx, results_dir)
    except Exception as exc:
        exp.status        = "failed"
        exp.error_message = str(exc)
        exp.updated_at    = datetime.utcnow()
        db.session.commit()
        return jsonify({"error": f"Training failed: {exc}"}), 500

    # ── Persist results ───────────────────────────────────────────────────────
    n_completed = 0
    for r in model_results:
        row = ExperimentResult(
            experiment_id          = exp_id,
            model_name             = r["model_name"],
            metrics_json           = json.dumps(r["metrics"])             if r["metrics"]             else None,
            feature_importance_json= json.dumps(r["feature_importance"])  if r.get("feature_importance") else None,
            model_file_path        = r["model_file_path"],
            training_time          = r["training_time"],
            status                 = r["status"],
            error_message          = r["error_message"],
        )
        db.session.add(row)
        if r["status"] == "completed":
            n_completed += 1

    exp.status     = "completed" if n_completed > 0 else "failed"
    exp.error_message = None if n_completed > 0 else "All models failed to train."
    exp.updated_at = datetime.utcnow()

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": f"Failed to save results: {exc}"}), 500

    saved = ExperimentResult.query.filter_by(experiment_id=exp_id).all()
    return jsonify({
        "status":        exp.status,
        "experiment_id": exp_id,
        "total_models":  len(model_results),
        "completed":     n_completed,
        "failed":        len(model_results) - n_completed,
        "results":       [r.to_dict() for r in saved],
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /experiments/<id>/status
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/<int:exp_id>/status", methods=["GET"])
@jwt_required()
def experiment_status(exp_id):
    user_id = int(get_jwt_identity())
    exp     = Experiment.query.filter_by(id=exp_id, user_id=user_id).first()
    if not exp:
        return jsonify({"error": "Experiment not found."}), 404

    return jsonify({
        "experiment_id": exp_id,
        "name":          exp.name,
        "status":        exp.status,
        "error_message": exp.error_message,
        "updated_at":    exp.updated_at.isoformat() if exp.updated_at else None,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /experiments/<id>/results
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/<int:exp_id>/results", methods=["GET"])
@jwt_required()
def experiment_results(exp_id):
    user_id = int(get_jwt_identity())
    exp     = Experiment.query.filter_by(id=exp_id, user_id=user_id).first()
    if not exp:
        return jsonify({"error": "Experiment not found."}), 404

    return jsonify({
        "status":        "ok",
        "experiment_id": exp_id,
        "name":          exp.name,
        "problem_type":  exp.problem_type,
        "exp_status":    exp.status,
        "total":         len(exp.results),
        "results":       [r.to_dict() for r in exp.results],
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /experiments/<id>/results/best
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/<int:exp_id>/results/best", methods=["GET"])
@jwt_required()
def best_result(exp_id):
    """
    Returns the single best-performing model based on the primary metric
    for that problem type:
      classification → f1_score   (higher better)
      regression     → r2_score   (higher better)
      clustering     → silhouette_score (higher better)
    """
    user_id = int(get_jwt_identity())
    exp     = Experiment.query.filter_by(id=exp_id, user_id=user_id).first()
    if not exp:
        return jsonify({"error": "Experiment not found."}), 404

    completed = [r for r in exp.results if r.status == "completed"]
    if not completed:
        return jsonify({"error": "No completed results found for this experiment."}), 404

    primary_metric, higher_better = _PRIMARY_METRIC.get(
        exp.problem_type, ("f1_score", True)
    )

    best      = None
    best_val  = None

    for r in completed:
        metrics = json.loads(r.metrics_json) if r.metrics_json else {}
        val     = metrics.get(primary_metric)
        if val is None:
            continue
        if best_val is None:
            best, best_val = r, val
        elif higher_better and val > best_val:
            best, best_val = r, val
        elif not higher_better and val < best_val:
            best, best_val = r, val

    if not best:
        return jsonify({
            "error": (
                f"Could not determine best model — metric '{primary_metric}' "
                "not found in any completed result."
            )
        }), 404

    return jsonify({
        "status":          "ok",
        "primary_metric":  primary_metric,
        "best_value":      best_val,
        "best_model":      best.to_dict(),
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /experiments/<id>/results/compare
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/<int:exp_id>/results/compare", methods=["GET"])
@jwt_required()
def compare_results(exp_id):
    """
    Returns a flat side-by-side table — one row per model,
    all scalar metrics as columns.  Lists / matrices (confusion_matrix,
    cluster_distribution) are excluded from the comparison table but
    remain available via /results.
    """
    user_id = int(get_jwt_identity())
    exp     = Experiment.query.filter_by(id=exp_id, user_id=user_id).first()
    if not exp:
        return jsonify({"error": "Experiment not found."}), 404

    if not exp.results:
        return jsonify({"error": "No results found. Run the experiment first."}), 404

    comparison = []
    for r in exp.results:
        row = {
            "model_name":    r.model_name,
            "status":        r.status,
            "training_time": r.training_time,
        }
        if r.status == "completed" and r.metrics_json:
            for k, v in json.loads(r.metrics_json).items():
                if isinstance(v, (int, float)) and v is not None:
                    row[k] = v          # scalars only in compare view
        else:
            row["error_message"] = r.error_message
        comparison.append(row)

    # Sort completed first, then by primary metric descending
    primary_metric, higher_better = _PRIMARY_METRIC.get(exp.problem_type, ("f1_score", True))

    def sort_key(row):
        val = row.get(primary_metric)
        if val is None:
            return (1, 0)
        return (0, -val if higher_better else val)

    comparison.sort(key=sort_key)

    return jsonify({
        "status":          "ok",
        "experiment_id":   exp_id,
        "problem_type":    exp.problem_type,
        "primary_metric":  primary_metric,
        "comparison":      comparison,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /experiments/<id>/download/<model_name>
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/experiments/<int:exp_id>/download/<model_name>", methods=["GET"])
@jwt_required()
def download_model(exp_id, model_name):
    user_id = int(get_jwt_identity())
    exp     = Experiment.query.filter_by(id=exp_id, user_id=user_id).first()
    if not exp:
        return jsonify({"error": "Experiment not found."}), 404

    result = next(
        (r for r in exp.results if r.model_name == model_name and r.status == "completed"),
        None,
    )
    if not result:
        return jsonify({
            "error": f"No completed result for model '{model_name}'.",
            "available": [r.model_name for r in exp.results if r.status == "completed"],
        }), 404

    if not result.model_file_path:
        return jsonify({"error": "Model file path not recorded."}), 404

    abs_path = _abs(result.model_file_path)
    if not os.path.exists(abs_path):
        return jsonify({"error": "Model .pkl file not found on disk."}), 404

    return send_file(abs_path, as_attachment=True, download_name=f"{model_name}.pkl")


# ─────────────────────────────────────────────────────────────────────────────
# GET /dashboard
# ─────────────────────────────────────────────────────────────────────────────
@experiments_bp.route("/dashboard", methods=["GET"])
@jwt_required()
def dashboard():
    """
    Returns a single-call summary for the authenticated user:
      - counts (datasets, preprocessed, experiments by status)
      - recent 5 items from each category
      - best experiment result across all completed experiments
    """
    user_id = int(get_jwt_identity())

    # ── Counts ────────────────────────────────────────────────────────────────
    total_datasets     = Dataset.query.filter_by(user_id=user_id).count()
    total_preprocessed = PreprocessedDataset.query.filter_by(user_id=user_id).count()
    total_experiments  = Experiment.query.filter_by(user_id=user_id).count()

    exp_by_status = {
        s: Experiment.query.filter_by(user_id=user_id, status=s).count()
        for s in ("created", "running", "completed", "failed")
    }

    exp_by_type = {
        pt: Experiment.query.filter_by(user_id=user_id, problem_type=pt).count()
        for pt in ("classification", "regression", "clustering")
    }

    # Count completed results grouped by model_name
    _models_rows = (
        db.session.query(ExperimentResult.model_name, func.count(ExperimentResult.id))
        .join(Experiment, ExperimentResult.experiment_id == Experiment.id)
        .filter(Experiment.user_id == user_id, ExperimentResult.status == "completed")
        .group_by(ExperimentResult.model_name)
        .all()
    )
    models_used = [{"model_name": name, "count": cnt} for name, cnt in _models_rows]
    models_used.sort(key=lambda x: -x["count"])

    # ── Recent items ──────────────────────────────────────────────────────────
    recent_datasets = (
        Dataset.query.filter_by(user_id=user_id)
        .order_by(Dataset.uploaded_at.desc()).limit(5).all()
    )
    recent_preprocessed = (
        PreprocessedDataset.query.filter_by(user_id=user_id)
        .order_by(PreprocessedDataset.created_at.desc()).limit(5).all()
    )
    recent_experiments = (
        Experiment.query.filter_by(user_id=user_id)
        .order_by(Experiment.created_at.desc()).limit(5).all()
    )

    # ── Best result across all completed experiments ───────────────────────────
    top_models = []
    completed_exps = (
        Experiment.query.filter_by(user_id=user_id, status="completed").all()
    )
    for exp in completed_exps:
        primary_metric, higher_better = _PRIMARY_METRIC.get(exp.problem_type, ("f1_score", True))
        best_val  = None
        best_name = None
        for r in exp.results:
            if r.status != "completed" or not r.metrics_json:
                continue
            val = json.loads(r.metrics_json).get(primary_metric)
            if val is None:
                continue
            if best_val is None or (higher_better and val > best_val) or (not higher_better and val < best_val):
                best_val  = val
                best_name = r.model_name
        if best_name:
            top_models.append({
                "experiment_id":   exp.id,
                "experiment_name": exp.name,
                "problem_type":    exp.problem_type,
                "best_model":      best_name,
                "primary_metric":  primary_metric,
                "best_value":      best_val,
            })

    return jsonify({
        "status": "ok",
        "summary": {
            "total_datasets":        total_datasets,
            "total_preprocessed":    total_preprocessed,
            "total_experiments":     total_experiments,
            "experiments_by_status": exp_by_status,
            "experiments_by_type":   exp_by_type,
            "models_used":           models_used,
        },
        "recent_datasets":     [d.to_dict() for d in recent_datasets],
        "recent_preprocessed": [p.to_dict() for p in recent_preprocessed],
        "recent_experiments":  [e.to_dict() for e in recent_experiments],
        "top_models":          top_models,
    }), 200
