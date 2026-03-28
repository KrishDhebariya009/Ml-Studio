"""
ml/metrics.py
-------------
Metric computation for each problem type.

All functions return a plain dict with float / list values
(safe to JSON-serialise immediately).
"""

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
    mean_squared_error,
    mean_absolute_error,
    r2_score,
    silhouette_score,
    davies_bouldin_score,
    calinski_harabasz_score,
)


# ── Classification ────────────────────────────────────────────────────────────

def compute_classification_metrics(y_true, y_pred, y_prob=None) -> dict:
    """
    Parameters
    ----------
    y_true  : array-like of true labels
    y_pred  : array-like of predicted labels
    y_prob  : (optional) predict_proba output  shape (n, n_classes)

    Returns dict with: accuracy, precision, recall, f1_score,
                       roc_auc (if y_prob given), confusion_matrix
    """
    y_true = np.array(y_true)
    y_pred = np.array(y_pred)

    classes  = np.unique(y_true)
    is_binary = len(classes) == 2
    avg      = "binary" if is_binary else "weighted"

    metrics = {
        "accuracy":  round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, average=avg, zero_division=0)), 4),
        "recall":    round(float(recall_score(y_true, y_pred, average=avg, zero_division=0)), 4),
        "f1_score":  round(float(f1_score(y_true, y_pred, average=avg, zero_division=0)), 4),
    }

    # ROC-AUC — requires probability scores
    if y_prob is not None:
        try:
            if is_binary:
                metrics["roc_auc"] = round(float(roc_auc_score(y_true, y_prob[:, 1])), 4)
            else:
                metrics["roc_auc"] = round(
                    float(roc_auc_score(y_true, y_prob, multi_class="ovr", average="weighted")), 4
                )
        except Exception:
            metrics["roc_auc"] = None
    else:
        metrics["roc_auc"] = None

    # Confusion matrix as nested list
    metrics["confusion_matrix"] = confusion_matrix(y_true, y_pred).tolist()

    return metrics


# ── Regression ────────────────────────────────────────────────────────────────

def compute_regression_metrics(y_true, y_pred) -> dict:
    """
    Returns dict with: mse, rmse, mae, r2_score, mape
    """
    y_true = np.array(y_true, dtype=float)
    y_pred = np.array(y_pred, dtype=float)

    mse = float(mean_squared_error(y_true, y_pred))

    metrics = {
        "mse":      round(mse, 6),
        "rmse":     round(float(np.sqrt(mse)), 6),
        "mae":      round(float(mean_absolute_error(y_true, y_pred)), 6),
        "r2_score": round(float(r2_score(y_true, y_pred)), 4),
    }

    # MAPE — skip zero-valued actuals to avoid division by zero
    try:
        nonzero = y_true != 0
        if nonzero.sum() > 0:
            mape = np.mean(np.abs((y_true[nonzero] - y_pred[nonzero]) / y_true[nonzero])) * 100
            metrics["mape"] = round(float(mape), 4)
        else:
            metrics["mape"] = None
    except Exception:
        metrics["mape"] = None

    return metrics


# ── Clustering ────────────────────────────────────────────────────────────────

def compute_clustering_metrics(X, labels, model=None) -> dict:
    """
    Parameters
    ----------
    X      : numpy array (n_samples, n_features)
    labels : cluster labels from fit_predict (may contain -1 for DBSCAN noise)
    model  : fitted model object (used to extract inertia from KMeans)

    Returns dict with: n_clusters, noise_points, silhouette_score,
                       davies_bouldin_score, calinski_harabasz_score,
                       inertia (KMeans only), cluster_distribution
    """
    labels  = np.array(labels)
    metrics = {}

    # Cluster count — exclude DBSCAN noise label (-1)
    non_noise_labels = labels[labels != -1]
    n_clusters       = int(len(np.unique(non_noise_labels))) if len(non_noise_labels) > 0 else 0
    noise_count      = int(np.sum(labels == -1))

    metrics["n_clusters"]   = n_clusters
    metrics["noise_points"] = noise_count

    # Validity metrics — need ≥2 clusters and ≥2 non-noise samples
    valid_mask   = labels != -1
    X_valid      = X[valid_mask]
    lbl_valid    = labels[valid_mask]

    if n_clusters >= 2 and len(X_valid) >= 2:
        try:
            metrics["silhouette_score"] = round(float(silhouette_score(X_valid, lbl_valid)), 4)
        except Exception:
            metrics["silhouette_score"] = None

        try:
            metrics["davies_bouldin_score"] = round(float(davies_bouldin_score(X_valid, lbl_valid)), 4)
        except Exception:
            metrics["davies_bouldin_score"] = None

        try:
            metrics["calinski_harabasz_score"] = round(float(calinski_harabasz_score(X_valid, lbl_valid)), 4)
        except Exception:
            metrics["calinski_harabasz_score"] = None
    else:
        metrics["silhouette_score"]        = None
        metrics["davies_bouldin_score"]    = None
        metrics["calinski_harabasz_score"] = None

    # KMeans inertia
    metrics["inertia"] = round(float(model.inertia_), 4) if (model and hasattr(model, "inertia_")) else None

    # Cluster size distribution
    dist = {}
    for lbl in np.unique(labels):
        key       = f"cluster_{int(lbl)}" if lbl != -1 else "noise"
        dist[key] = int(np.sum(labels == lbl))
    metrics["cluster_distribution"] = dist

    return metrics
