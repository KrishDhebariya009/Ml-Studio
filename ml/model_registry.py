"""
ml/model_registry.py
--------------------
Single source of truth for every model available in the system.

Structure per entry:
  "ModelKey": {
      "class"          : sklearn class (or xgboost)
      "default_params" : dict passed to __init__
      "description"    : one-line description shown in /models/available
  }

XGBoost is optional — gracefully skipped if not installed.
"""

from sklearn.linear_model import (
    LogisticRegression, LinearRegression, Ridge, Lasso,
)
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import SVC, SVR
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.naive_bayes import GaussianNB
from sklearn.cluster import KMeans, DBSCAN, AgglomerativeClustering
from sklearn.mixture import GaussianMixture

try:
    from xgboost import XGBClassifier, XGBRegressor
    _XGBOOST = True
except ImportError:
    _XGBOOST = False

try:
    from ml.lstm_model import LSTMRegressor
    _LSTM = True
except ImportError:
    _LSTM = False


# ── Classification ────────────────────────────────────────────────────────────

CLASSIFICATION_MODELS = {
    "LogisticRegression": {
        "class":          LogisticRegression,
        "default_params": {"max_iter": 1000, "random_state": 42},
        "description":    "Linear model for binary / multiclass. Fast and interpretable.",
    },
    "KNN": {
        "class":          KNeighborsClassifier,
        "default_params": {"n_neighbors": 5},
        "description":    "Instance-based learning; no training phase, sensitive to scale.",
    },
    "SVM": {
        "class":          SVC,
        "default_params": {"kernel": "rbf", "probability": True, "random_state": 42},
        "description":    "Support Vector Machine. Effective in high-dimensional spaces.",
    },
    "DecisionTree": {
        "class":          DecisionTreeClassifier,
        "default_params": {"random_state": 42},
        "description":    "Single decision tree. Highly interpretable, prone to overfit.",
    },
    "RandomForest": {
        "class":          RandomForestClassifier,
        "default_params": {"n_estimators": 100, "random_state": 42},
        "description":    "Ensemble of decision trees. Robust, accurate, handles missing.",
    },
    "NaiveBayes": {
        "class":          GaussianNB,
        "default_params": {},
        "description":    "Probabilistic Bayes classifier. Very fast, works well with small data.",
    },
}

if _XGBOOST:
    CLASSIFICATION_MODELS["XGBoost"] = {
        "class":          XGBClassifier,
        "default_params": {
            "n_estimators": 100, "random_state": 42,
            "eval_metric": "logloss", "verbosity": 0,
        },
        "description": "Gradient boosted trees. State-of-the-art on most tabular tasks.",
    }


# ── Regression ────────────────────────────────────────────────────────────────

REGRESSION_MODELS = {
    "LinearRegression": {
        "class":          LinearRegression,
        "default_params": {},
        "description":    "Ordinary least squares. Baseline for any regression task.",
    },
    "Ridge": {
        "class":          Ridge,
        "default_params": {"alpha": 1.0},
        "description":    "OLS with L2 regularisation. Handles multicollinearity well.",
    },
    "Lasso": {
        "class":          Lasso,
        "default_params": {"alpha": 1.0, "max_iter": 1000},
        "description":    "OLS with L1 regularisation. Performs implicit feature selection.",
    },
    "DecisionTreeRegressor": {
        "class":          DecisionTreeRegressor,
        "default_params": {"random_state": 42},
        "description":    "Non-linear tree-based regression. Easy to interpret.",
    },
    "RandomForestRegressor": {
        "class":          RandomForestRegressor,
        "default_params": {"n_estimators": 100, "random_state": 42},
        "description":    "Ensemble of regression trees. Reduces variance vs single tree.",
    },
    "SVR": {
        "class":          SVR,
        "default_params": {"kernel": "rbf"},
        "description":    "Support Vector Regression. Strong on small-to-medium datasets.",
    },
}

if _XGBOOST:
    REGRESSION_MODELS["XGBoostRegressor"] = {
        "class":          XGBRegressor,
        "default_params": {"n_estimators": 100, "random_state": 42, "verbosity": 0},
        "description":    "Gradient boosted trees for regression. Generally top-performer.",
    }

if _LSTM:
    REGRESSION_MODELS["LSTMRegressor"] = {
        "class":          LSTMRegressor,
        "default_params": {
            "units":             64,
            "window":            10,
            "epochs":            100,
            "batch":             32,
            "dropout":           0.2,
            "patience":          10,
            "max_train_samples": 20000,
            "verbose":           0,
        },
        "description": "Stacked LSTM neural network for time-series regression. Captures temporal patterns across a 10-day window.",
    }


# ── Clustering ────────────────────────────────────────────────────────────────

CLUSTERING_MODELS = {
    "KMeans": {
        "class":          KMeans,
        "default_params": {"n_clusters": 3, "random_state": 42, "n_init": 10},
        "description":    "Partition into k clusters minimising inertia. Fast and popular.",
    },
    "DBSCAN": {
        "class":          DBSCAN,
        "default_params": {"eps": 0.5, "min_samples": 5},
        "description":    "Density-based. Discovers arbitrary shapes and labels noise points.",
    },
    "AgglomerativeClustering": {
        "class":          AgglomerativeClustering,
        "default_params": {"n_clusters": 3, "linkage": "ward"},
        "description":    "Hierarchical bottom-up clustering. No need to pre-scale data.",
    },
    "GaussianMixture": {
        "class":          GaussianMixture,
        "default_params": {"n_components": 3, "random_state": 42},
        "description":    "Probabilistic model with Gaussian components. Soft assignments.",
    },
}


# ── Registry map ──────────────────────────────────────────────────────────────

MODEL_REGISTRY = {
    "classification": CLASSIFICATION_MODELS,
    "regression":     REGRESSION_MODELS,
    "clustering":     CLUSTERING_MODELS,
}


# ── Public helpers ────────────────────────────────────────────────────────────

def get_model(problem_type: str, model_name: str, custom_params: dict = None):
    """
    Instantiate and return a model.
    Raises ValueError if problem_type or model_name is unknown.
    custom_params override the registry defaults.
    """
    registry = MODEL_REGISTRY.get(problem_type.lower())
    if registry is None:
        raise ValueError(
            f"Unknown problem_type '{problem_type}'. "
            f"Must be one of: {list(MODEL_REGISTRY)}"
        )
    entry = registry.get(model_name)
    if entry is None:
        raise ValueError(
            f"Model '{model_name}' not available for '{problem_type}'. "
            f"Available: {list(registry)}"
        )
    params = dict(entry["default_params"])
    if custom_params:
        params.update(custom_params)
    return entry["class"](**params)


def list_models(problem_type: str = None):
    """
    Return model catalog.
    If problem_type is given, return list for that type only.
    Otherwise return dict keyed by problem_type.
    """
    if problem_type:
        pt = problem_type.lower()
        registry = MODEL_REGISTRY.get(pt)
        if registry is None:
            raise ValueError(
                f"Unknown problem_type '{problem_type}'. "
                f"Must be one of: {list(MODEL_REGISTRY)}"
            )
        return [
            {
                "model_name":     name,
                "description":    info["description"],
                "default_params": info["default_params"],
            }
            for name, info in registry.items()
        ]

    return {
        pt: [
            {
                "model_name":     name,
                "description":    info["description"],
                "default_params": info["default_params"],
            }
            for name, info in registry.items()
        ]
        for pt, registry in MODEL_REGISTRY.items()
    }
