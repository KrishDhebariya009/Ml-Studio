import os
import hashlib

import numpy as np
import pandas as pd
from flask import Blueprint, request, jsonify, send_file, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from werkzeug.utils import secure_filename

from models.database import db, Dataset, User
from preprocessing.analyzer import DatasetAnalyzer

datasets_bp = Blueprint('datasets', __name__, url_prefix='/datasets')

ALLOWED_EXTENSIONS = {'csv', 'xls', 'xlsx'}


def _allowed(filename: str) -> bool:
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def _sha256(file_storage) -> str:
    """Compute SHA-256 of an open FileStorage object, then seek back to 0."""
    h = hashlib.sha256()
    for chunk in iter(lambda: file_storage.read(8192), b''):
        h.update(chunk)
    file_storage.seek(0)
    return h.hexdigest()


def _datasets_root() -> str:
    basedir = os.path.abspath(os.path.dirname(current_app.root_path))
    return os.path.join(current_app.root_path, 'datasets')


# ---------------------------------------------------------------------------
# POST /datasets/upload
# ---------------------------------------------------------------------------
@datasets_bp.route('/upload', methods=['POST'])
@jwt_required()
def upload():
    user_id = int(get_jwt_identity())

    if 'file' not in request.files:
        return jsonify({"error": "No file part in the request. Use key 'file'"}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No file selected"}), 400

    if not _allowed(file.filename):
        return jsonify({"error": "Only .csv, .xls, .xlsx files are allowed"}), 400

    # Compute hash before saving
    file_hash = _sha256(file)

    # Deduplication: same hash + same user → return existing record
    existing = Dataset.query.filter_by(user_id=user_id, file_hash=file_hash).first()
    if existing:
        return jsonify({
            "msg": "File already uploaded (duplicate detected)",
            "dataset": existing.to_dict()
        }), 200

    # Build destination path:  datasets/<user_id>/<safe_filename>
    safe_name = secure_filename(file.filename)
    user_dir  = os.path.join(_datasets_root(), str(user_id))
    os.makedirs(user_dir, exist_ok=True)
    dest_path = os.path.join(user_dir, safe_name)

    # If the exact filename already exists for this user, prefix with hash fragment
    if os.path.exists(dest_path):
        name, ext = os.path.splitext(safe_name)
        safe_name  = f"{name}_{file_hash[:8]}{ext}"
        dest_path  = os.path.join(user_dir, safe_name)

    file.save(dest_path)

    # Store relative path in DB (portable across environments)
    rel_path = os.path.join('datasets', str(user_id), safe_name).replace('\\', '/')

    dataset = Dataset(
        name      = file.filename,
        file_path = rel_path,
        file_hash = file_hash,
        user_id   = user_id,
    )
    db.session.add(dataset)
    db.session.commit()

    return jsonify({"msg": "File uploaded successfully", "dataset": dataset.to_dict()}), 201


# ---------------------------------------------------------------------------
# GET /datasets/
# ---------------------------------------------------------------------------
@datasets_bp.route('/', methods=['GET'])
@jwt_required()
def list_datasets():
    user_id  = int(get_jwt_identity())
    datasets = Dataset.query.filter_by(user_id=user_id).order_by(Dataset.uploaded_at.desc()).all()
    return jsonify({"datasets": [d.to_dict() for d in datasets], "total": len(datasets)}), 200


# ---------------------------------------------------------------------------
# GET /datasets/<id>
# ---------------------------------------------------------------------------
@datasets_bp.route('/<int:dataset_id>', methods=['GET'])
@jwt_required()
def get_dataset(dataset_id):
    user_id = int(get_jwt_identity())
    dataset = Dataset.query.filter_by(id=dataset_id, user_id=user_id).first()
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404
    return jsonify({"dataset": dataset.to_dict()}), 200


# ---------------------------------------------------------------------------
# DELETE /datasets/<id>
# ---------------------------------------------------------------------------
@datasets_bp.route('/<int:dataset_id>', methods=['DELETE'])
@jwt_required()
def delete_dataset(dataset_id):
    user_id = int(get_jwt_identity())
    dataset = Dataset.query.filter_by(id=dataset_id, user_id=user_id).first()
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    # Remove file from disk
    abs_path = os.path.join(current_app.root_path, dataset.file_path)
    if os.path.exists(abs_path):
        os.remove(abs_path)

    db.session.delete(dataset)
    db.session.commit()
    return jsonify({"msg": f"Dataset '{dataset.name}' deleted"}), 200


# ---------------------------------------------------------------------------
# GET /datasets/<id>/download
# ---------------------------------------------------------------------------
@datasets_bp.route('/<int:dataset_id>/download', methods=['GET'])
@jwt_required()
def download_dataset(dataset_id):
    user_id = int(get_jwt_identity())
    dataset = Dataset.query.filter_by(id=dataset_id, user_id=user_id).first()
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    abs_path = os.path.join(current_app.root_path, dataset.file_path)
    if not os.path.exists(abs_path):
        return jsonify({"error": "File not found on disk"}), 404

    return send_file(abs_path, as_attachment=True, download_name=dataset.name)


# ---------------------------------------------------------------------------
# GET /datasets/<id>/meta  — profile a raw dataset
# ---------------------------------------------------------------------------
@datasets_bp.route('/<int:dataset_id>/meta', methods=['GET'])
@jwt_required()
def dataset_meta(dataset_id):
    user_id = int(get_jwt_identity())
    dataset = Dataset.query.filter_by(id=dataset_id, user_id=user_id).first()
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    abs_path = os.path.join(current_app.root_path, dataset.file_path)
    if not os.path.exists(abs_path):
        return jsonify({"error": "File not found on disk"}), 404

    try:
        df   = DatasetAnalyzer.load_dataframe(abs_path)
        meta = DatasetAnalyzer.compute_meta(df)
    except Exception as e:
        return jsonify({"error": f"Failed to analyse dataset: {str(e)}"}), 500

    return jsonify({
        "dataset_id": dataset_id,
        "name":       dataset.name,
        "meta":       meta,
    }), 200


# ---------------------------------------------------------------------------
# GET /datasets/<id>/analyze?target=<col>  — detailed column inspection
# ---------------------------------------------------------------------------
def _compute_inspect(df: pd.DataFrame, target: str, name: str, source_id: int) -> dict:
    """Compute per-column stats + missing chart + correlation chart for inspector."""
    rows, _ = df.shape
    numeric_cols = df.select_dtypes(include='number').columns.tolist()

    col_stats = []
    for col in df.columns:
        series = df[col]
        missing = int(series.isna().sum())
        stat = {
            "name":          col,
            "dtype":         str(series.dtype),
            "missing_count": missing,
            "missing_pct":   round(missing / rows * 100, 2) if rows > 0 else 0.0,
            "mean": None, "std": None, "min": None, "max": None,
        }
        if col in numeric_cols and not series.isna().all():
            stat["mean"] = round(float(series.mean()), 4)
            stat["std"]  = round(float(series.std()),  4)
            stat["min"]  = round(float(series.min()),  4)
            stat["max"]  = round(float(series.max()),  4)
        col_stats.append(stat)

    # Missing values chart: top-15 columns with any missing
    missing_data = sorted(
        [{"col": c["name"], "missing_pct": c["missing_pct"]} for c in col_stats if c["missing_count"] > 0],
        key=lambda x: -x["missing_pct"]
    )[:15]

    # Correlation chart: numeric columns correlated with target
    correlations = []
    if target and target in numeric_cols:
        for col in numeric_cols:
            if col == target:
                continue
            try:
                corr = float(df[col].corr(df[target]))
                if not np.isnan(corr):
                    correlations.append({"col": col, "correlation": round(corr, 4)})
            except Exception:
                pass
        correlations.sort(key=lambda x: -abs(x["correlation"]))
        correlations = correlations[:20]

    return {
        "source":       name,
        "source_id":    source_id,
        "rows":         rows,
        "cols":         len(df.columns),
        "columns":      df.columns.tolist(),
        "col_stats":    col_stats,
        "missing_data": missing_data,
        "correlations": correlations,
        "target":       target,
    }


@datasets_bp.route('/<int:dataset_id>/analyze', methods=['GET'])
@jwt_required()
def analyze_dataset(dataset_id):
    user_id = int(get_jwt_identity())
    dataset = Dataset.query.filter_by(id=dataset_id, user_id=user_id).first()
    if not dataset:
        return jsonify({"error": "Dataset not found"}), 404

    abs_path = os.path.join(current_app.root_path, dataset.file_path)
    if not os.path.exists(abs_path):
        return jsonify({"error": "File not found on disk"}), 404

    target = request.args.get('target') or None
    try:
        df = DatasetAnalyzer.load_dataframe(abs_path)
        return jsonify(_compute_inspect(df, target, dataset.name, dataset_id)), 200
    except Exception as e:
        return jsonify({"error": f"Failed to analyse dataset: {str(e)}"}), 500
