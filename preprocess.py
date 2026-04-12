"""
Preprocessing blueprint — 9 routes.

Routes
------
POST   /preprocess/generate          — analyse dataset, return candidate pipelines
GET    /preprocess/steps             — static catalog of all step types + params
POST   /preprocess/validate          — validate a pipeline JSON before applying
POST   /preprocess/apply             — execute pipeline, save result, store in DB

GET    /preprocessed/                — list all preprocessed datasets (auth user)
GET    /preprocessed/<id>            — full detail (pipeline + log)
GET    /preprocessed/<id>/preview    — first N rows as JSON
GET    /preprocessed/<id>/download   — download output CSV
DELETE /preprocessed/<id>            — delete file + DB record
"""

import hashlib
import json
import os

import pandas as pd
from flask import Blueprint, current_app, jsonify, request, send_file
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.utils import secure_filename

from models.database import Dataset, PreprocessedDataset, db

# ─────────────────────────────────────────────────────────────────────────────
# Internal helper — load file from either a raw dataset or a preprocessed one
# ─────────────────────────────────────────────────────────────────────────────
def _resolve_source(body: dict, user_id: int):
    """
    Accepts body with 'dataset_id' OR 'preprocessed_id'.
    Returns (source_label, abs_path, error_response | None)
    source_label is 'dataset:<id>' or 'preprocessed:<id>'
    """
    dataset_id      = body.get('dataset_id')
    preprocessed_id = body.get('preprocessed_id')

    if preprocessed_id:
        pre = PreprocessedDataset.query.filter_by(id=int(preprocessed_id), user_id=user_id).first()
        if not pre:
            return None, None, (jsonify({"error": "Preprocessed dataset not found."}), 404)
        path = os.path.join(current_app.root_path, pre.file_path)
        if not os.path.exists(path):
            return None, None, (jsonify({"error": "Preprocessed file not found on disk."}), 404)
        return f"preprocessed:{preprocessed_id}", path, None

    if dataset_id:
        ds, result = _load_dataset(int(dataset_id), user_id)
        if ds is None:
            return None, None, result
        return f"dataset:{dataset_id}", result, None

    return None, None, (jsonify({"error": "dataset_id or preprocessed_id is required."}), 400)
from preprocessing.analyzer import DatasetAnalyzer
from preprocessing.executor import PipelineExecutor
from preprocessing.pipeline_gen import PipelineGenerator
from preprocessing.steps import STEP_REGISTRY, STEPS_CATALOG

preprocess_bp = Blueprint('preprocess', __name__)


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────
def _abs(rel_path: str) -> str:
    """Convert a relative DB path to an absolute disk path."""
    return os.path.join(current_app.root_path, rel_path)


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def _pipeline_hash(pipeline: list) -> str:
    """
    Stable SHA-256 of a pipeline list (used as cache key).
    Steps are sorted by step_order before hashing so that two pipelines
    with the same steps in different list positions produce the same hash.
    """
    normalised = sorted(pipeline, key=lambda s: s.get('step_order', 9999))
    canonical  = json.dumps(normalised, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()


def _load_dataset(dataset_id: int, user_id: int):
    """Return (Dataset, abs_path) or (None, error_response)."""
    ds = Dataset.query.filter_by(id=dataset_id, user_id=user_id).first()
    if not ds:
        return None, (jsonify({"error": "Dataset not found"}), 404)
    path = _abs(ds.file_path)
    if not os.path.exists(path):
        return None, (jsonify({"error": "Dataset file not found on disk"}), 404)
    return ds, path


def _validate_pipeline_structure(pipeline) -> list[str]:
    """Return list of error strings (empty = valid)."""
    errors = []
    if not isinstance(pipeline, list) or len(pipeline) == 0:
        errors.append("pipeline must be a non-empty JSON array.")
        return errors
    orders = []
    for i, step in enumerate(pipeline):
        if not isinstance(step, dict):
            errors.append(f"Step[{i}] must be a JSON object.")
            continue
        if 'step_name' not in step:
            errors.append(f"Step[{i}] missing 'step_name'.")
        elif step['step_name'] not in STEP_REGISTRY:
            errors.append(
                f"Step[{i}] has unknown step_name '{step['step_name']}'. "
                f"Valid names: {sorted(STEP_REGISTRY)}."
            )
        if 'step_order' not in step:
            errors.append(f"Step[{i}] missing 'step_order'.")
        else:
            try:
                o = int(step['step_order'])
                if o < 1:
                    errors.append(f"Step[{i}] step_order must be ≥ 1.")
                else:
                    orders.append(o)
            except (TypeError, ValueError):
                errors.append(f"Step[{i}] step_order must be an integer.")
        if 'params' in step and not isinstance(step['params'], dict):
            errors.append(f"Step[{i}] 'params' must be a JSON object.")
    if len(orders) != len(set(orders)):
        errors.append("Duplicate step_order values found — each must be unique.")
    return errors


# ─────────────────────────────────────────────────────────────────────────────
# POST /preprocess/generate
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocess/generate', methods=['POST'])
@jwt_required()
def generate_pipeline():
    """
    Accepts either:
      {"dataset_id": X, "problem_type": "..."}
      {"preprocessed_id": X, "problem_type": "..."}   ← analyze already-preprocessed file

    Returns pipeline candidates tailored to the file's actual structure.
    """
    user_id = int(get_jwt_identity())
    body    = request.get_json(silent=True) or {}

    problem_type    = (body.get('problem_type') or '').strip()
    dataset_id      = body.get('dataset_id')
    preprocessed_id = body.get('preprocessed_id')

    if not dataset_id and not preprocessed_id:
        return jsonify({"error": "dataset_id or preprocessed_id is required."}), 400
    if not problem_type:
        return jsonify({"error": "problem_type is required "
                                  "(classification | regression | clustering | not_sure)."}), 400

    # ── Resolve file path ─────────────────────────────────────────────────────
    if preprocessed_id:
        pre = PreprocessedDataset.query.filter_by(id=int(preprocessed_id), user_id=user_id).first()
        if not pre:
            return jsonify({"error": "Preprocessed dataset not found."}), 404
        abs_path = os.path.join(current_app.root_path, pre.file_path)
        if not os.path.exists(abs_path):
            return jsonify({"error": "Preprocessed file not found on disk."}), 404
        source_key  = 'preprocessed_id'
        source_val  = int(preprocessed_id)
    else:
        ds, result = _load_dataset(int(dataset_id), user_id)
        if ds is None:
            return result
        abs_path   = result
        source_key = 'dataset_id'
        source_val = int(dataset_id)

    # ── Analyse file + generate candidates ───────────────────────────────────
    try:
        df   = DatasetAnalyzer.load_dataframe(abs_path)
        meta = DatasetAnalyzer.compute_meta(df)
    except Exception as e:
        return jsonify({"error": f"Failed to read dataset: {e}"}), 500

    try:
        gen        = PipelineGenerator()
        candidates = gen.generate(meta, problem_type)
    except ValueError as e:
        return jsonify({"error": str(e)}), 400
    except Exception as e:
        return jsonify({"error": f"Pipeline generation failed: {e}"}), 500

    return jsonify({
        "status":       "ok",
        source_key:     source_val,
        "problem_type": problem_type,
        "meta": {
            "rows":            meta['rows'],
            "cols":            meta['cols'],
            "num_cols":        len(meta['numeric_columns']),
            "cat_cols":        len(meta['categorical_columns']),
            "missing_summary": meta['missing_summary'],
            "id_candidates":   meta['id_candidates'],
            "high_missing":    meta['high_missing_cols'],
            "target_hint":     meta['target_hint'],
            "imbalance_info":  meta['imbalance_info'],
        },
        "candidates": candidates,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /preprocess/steps  — static catalog, no auth required
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocess/steps', methods=['GET'])
def list_steps():
    return jsonify({
        "status": "ok",
        "total":  len(STEPS_CATALOG),
        "steps":  STEPS_CATALOG,
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# POST /preprocess/validate
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocess/validate', methods=['POST'])
@jwt_required()
def validate_pipeline():
    body     = request.get_json(silent=True) or {}
    pipeline = body.get('pipeline')

    if pipeline is None:
        return jsonify({"error": "Request body must contain 'pipeline' key."}), 400

    errors = _validate_pipeline_structure(pipeline)
    if errors:
        return jsonify({"valid": False, "errors": errors}), 422

    return jsonify({
        "valid":       True,
        "step_count":  len(pipeline),
        "step_names":  [s['step_name'] for s in
                        sorted(pipeline, key=lambda x: x.get('step_order', 9999))],
        "pipeline_hash": _pipeline_hash(pipeline),
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# POST /preprocess/apply
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocess/apply', methods=['POST'])
@jwt_required()
def apply_pipeline():
    user_id = int(get_jwt_identity())
    body    = request.get_json(silent=True) or {}

    dataset_id      = body.get('dataset_id')
    pipeline        = body.get('pipeline')
    name            = body.get('name', '').strip()
    force_recompute = bool(body.get('force_recompute', False))

    # ── validate inputs ──────────────────────────────────────────────
    if not dataset_id:
        return jsonify({"error": "dataset_id is required."}), 400
    if not pipeline:
        return jsonify({"error": "pipeline is required."}), 400
    if not name:
        return jsonify({"error": "name is required."}), 400

    errs = _validate_pipeline_structure(pipeline)
    if errs:
        return jsonify({"error": "Invalid pipeline.", "details": errs}), 422

    ds, result = _load_dataset(int(dataset_id), user_id)
    if ds is None:
        return result
    abs_input_path = result

    # ── cache lookup ─────────────────────────────────────────────────
    # Cache key = (user_id, dataset_id, pipeline_hash).
    # Pipeline_hash is stable: steps sorted by step_order before hashing,
    # so clf_A and clf_B with different steps always produce different hashes.
    # Pass force_recompute=true to bypass and create a fresh version.
    p_hash = _pipeline_hash(pipeline)
    if not force_recompute:
        cached = PreprocessedDataset.query.filter_by(
            user_id=user_id, dataset_id=int(dataset_id),
            pipeline_hash=p_hash,
        ).first()
        # Also verify the source file hasn't been replaced (same raw file hash)
        if cached and cached.preprocessing_log:
            log_obj = json.loads(cached.preprocessing_log)
            if log_obj.get('dataset_file_hash') == ds.file_hash:
                return jsonify({
                    "status":          "success",
                    "cached":          True,
                    "message":         (
                        "This exact pipeline was already applied to this dataset. "
                        "Returning cached result. Pass force_recompute=true to reprocess."
                    ),
                    "preprocessed_id": cached.id,
                    "name":            cached.name,
                    "file_path":       cached.file_path,
                    "file_hash":       cached.file_hash,
                    "rows_in":         cached.rows_in,
                    "rows_out":        cached.rows_out,
                    "cols_in":         cached.cols_in,
                    "cols_out":        cached.cols_out,
                    "created_at":      cached.created_at.isoformat(),
                }), 200

    # ── load dataset ─────────────────────────────────────────────────
    try:
        df = DatasetAnalyzer.load_dataframe(abs_input_path)
    except Exception as e:
        return jsonify({"error": f"Failed to read dataset: {e}"}), 500

    rows_in, cols_in = df.shape

    # ── execute pipeline ─────────────────────────────────────────────
    try:
        executor   = PipelineExecutor()
        result_df, exec_log = executor.execute(df, pipeline)
    except Exception as e:
        return jsonify({"error": f"Pipeline execution failed: {e}"}), 500

    rows_out, cols_out = result_df.shape

    # ── save output CSV ───────────────────────────────────────────────
    safe_name  = secure_filename(name)
    out_dir    = os.path.join(current_app.root_path, 'preprocessed', str(user_id))
    os.makedirs(out_dir, exist_ok=True)
    out_fname  = f"{safe_name}_{p_hash[:8]}.csv"
    out_abs    = os.path.join(out_dir, out_fname)
    try:
        result_df.to_csv(out_abs, index=False)
    except Exception as e:
        return jsonify({"error": f"Failed to save output file: {e}"}), 500

    out_hash = _sha256_file(out_abs)
    rel_path = f"preprocessed/{user_id}/{out_fname}"

    # ── build complete preprocessing_log ─────────────────────────────
    exec_log['dataset_file_hash']    = ds.file_hash
    exec_log['processed_file_path']  = rel_path
    exec_log['processed_file_hash']  = out_hash
    exec_log['rows_in']              = rows_in
    exec_log['rows_out']             = rows_out
    exec_log['cols_in']              = cols_in
    exec_log['cols_out']             = cols_out

    # ── persist to DB ─────────────────────────────────────────────────
    record = PreprocessedDataset(
        user_id           = user_id,
        dataset_id        = int(dataset_id),
        name              = name,
        file_path         = rel_path,
        file_hash         = out_hash,
        pipeline_hash     = p_hash,
        pipeline_json     = json.dumps(pipeline),
        preprocessing_log = json.dumps(exec_log),
        rows_in           = rows_in,
        rows_out          = rows_out,
        cols_in           = cols_in,
        cols_out          = cols_out,
    )
    try:
        db.session.add(record)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": f"DB save failed: {e}"}), 500

    return jsonify({
        "status":           "success",
        "cached":           False,
        "preprocessed_id":  record.id,
        "name":             record.name,
        "file_path":        record.file_path,
        "file_hash":        record.file_hash,
        "rows_in":          rows_in,
        "rows_out":         rows_out,
        "cols_in":          cols_in,
        "cols_out":         cols_out,
        "preprocessing_log": exec_log,
        "created_at":       record.created_at.isoformat(),
    }), 201


# ─────────────────────────────────────────────────────────────────────────────
# GET /preprocessed/
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocessed/', methods=['GET'])
@jwt_required()
def list_preprocessed():
    user_id = int(get_jwt_identity())
    items   = (PreprocessedDataset.query
               .filter_by(user_id=user_id)
               .order_by(PreprocessedDataset.created_at.desc())
               .all())
    return jsonify({
        "status": "ok",
        "total":  len(items),
        "items":  [i.to_dict() for i in items],
    }), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /preprocessed/<id>
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocessed/<int:pre_id>', methods=['GET'])
@jwt_required()
def get_preprocessed(pre_id):
    user_id = int(get_jwt_identity())
    record  = PreprocessedDataset.query.filter_by(id=pre_id, user_id=user_id).first()
    if not record:
        return jsonify({"error": "Preprocessed dataset not found."}), 404
    return jsonify(record.to_dict(include_pipeline=True, include_log=True)), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /preprocessed/<id>/preview?rows=10
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocessed/<int:pre_id>/preview', methods=['GET'])
@jwt_required()
def preview_preprocessed(pre_id):
    user_id = int(get_jwt_identity())
    record  = PreprocessedDataset.query.filter_by(id=pre_id, user_id=user_id).first()
    if not record:
        return jsonify({"error": "Preprocessed dataset not found."}), 404

    abs_path = _abs(record.file_path)
    if not os.path.exists(abs_path):
        return jsonify({"error": "File not found on disk."}), 404

    try:
        n  = min(int(request.args.get('rows', 10)), 1000)   # cap at 1000
        df = pd.read_csv(abs_path, nrows=n)
        return jsonify({
            "preprocessed_id": pre_id,
            "rows":            len(df),
            "columns":         df.columns.tolist(),
            "data":            df.where(pd.notna(df), None).values.tolist(),
        }), 200
    except Exception as e:
        return jsonify({"error": f"Preview failed: {e}"}), 500


# ─────────────────────────────────────────────────────────────────────────────
# GET /preprocessed/<id>/download
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocessed/<int:pre_id>/download', methods=['GET'])
@jwt_required()
def download_preprocessed(pre_id):
    user_id = int(get_jwt_identity())
    record  = PreprocessedDataset.query.filter_by(id=pre_id, user_id=user_id).first()
    if not record:
        return jsonify({"error": "Preprocessed dataset not found."}), 404

    abs_path = _abs(record.file_path)
    if not os.path.exists(abs_path):
        return jsonify({"error": "File not found on disk."}), 404

    return send_file(abs_path, as_attachment=True,
                     download_name=f"{record.name}.csv")


# ─────────────────────────────────────────────────────────────────────────────
# DELETE /preprocessed/<id>
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocessed/<int:pre_id>', methods=['DELETE'])
@jwt_required()
def delete_preprocessed(pre_id):
    user_id = int(get_jwt_identity())
    record  = PreprocessedDataset.query.filter_by(id=pre_id, user_id=user_id).first()
    if not record:
        return jsonify({"error": "Preprocessed dataset not found."}), 404

    abs_path = _abs(record.file_path)
    if os.path.exists(abs_path):
        os.remove(abs_path)

    db.session.delete(record)
    db.session.commit()
    return jsonify({"status": "ok", "message": f"Deleted '{record.name}'."}), 200


# ─────────────────────────────────────────────────────────────────────────────
# GET /preprocessed/<id>/analyze?target=<col>  — detailed column inspection
# ─────────────────────────────────────────────────────────────────────────────
@preprocess_bp.route('/preprocessed/<int:pre_id>/analyze', methods=['GET'])
@jwt_required()
def analyze_preprocessed(pre_id):
    from datasets import _compute_inspect
    user_id = int(get_jwt_identity())
    record  = PreprocessedDataset.query.filter_by(id=pre_id, user_id=user_id).first()
    if not record:
        return jsonify({"error": "Preprocessed dataset not found."}), 404

    abs_path = _abs(record.file_path)
    if not os.path.exists(abs_path):
        return jsonify({"error": "File not found on disk."}), 404

    target = request.args.get('target') or None
    try:
        df = pd.read_csv(abs_path, low_memory=False)
        return jsonify(_compute_inspect(df, target, record.name, pre_id)), 200
    except Exception as e:
        return jsonify({"error": f"Failed to analyse preprocessed dataset: {str(e)}"}), 500
