# ML Studio

A no-code machine learning platform where you upload a dataset, clean it, train multiple models, and understand what they actually learned — all from a browser.

Built as an end-to-end project covering the full ML lifecycle: data ingestion → preprocessing → training → explainability. No Jupyter notebooks, no command line.

![Python](https://img.shields.io/badge/Python-3.11-blue) ![Flask](https://img.shields.io/badge/Flask-3.0-lightgrey) ![React](https://img.shields.io/badge/React-18-61DAFB) ![Docker](https://img.shields.io/badge/Docker-Compose-2496ED)

---

## What it does

**Upload** a CSV or Excel file. The backend profiles it — missing values, cardinality, skewness, outliers — and suggests three ready-to-use cleaning pipelines (conservative, robust, high-dimensional). Pick one, tweak it, or build your own from the 15+ available preprocessing steps.

**Train** on the cleaned data. Choose from 20+ models across classification, regression, and clustering. All models train in one shot and results land side by side so you can compare F1 scores, R², Silhouette scores, and training times without switching tabs.

**Understand** what the model learned. Each trained model comes with feature importance rankings, SHAP explanations, LIME explanations, and a What-If tool where you type in custom values and get an instant prediction. There's also a basic bias detector that splits accuracy by a sensitive column (e.g., gender, age group) to surface disparate outcomes.

---

## Tech stack

**Backend** — Flask (blueprints), SQLAlchemy, Flask-JWT-Extended, scikit-learn, XGBoost, TensorFlow (LSTM), SHAP, LIME, Pandas, Joblib

**Frontend** — React 18, React Router, Axios, Recharts, Tailwind CSS, Vite

**Database** — SQLite for local dev, PostgreSQL 15 in Docker

**DevOps** — Docker Compose (three services: db, backend, frontend)

---

## Project structure

```
ml-studio/
├── app.py                  # Flask app factory
├── authorization.py        # Register / login / logout endpoints
├── datasets.py             # Upload, list, delete datasets
├── preprocess.py           # Pipeline generation & execution
├── experiments.py          # Experiment config & training orchestration
├── explain.py              # SHAP, LIME, What-If, bias detection
│
├── models/
│   └── database.py         # 7 SQLAlchemy tables
│
├── ml/
│   ├── model_registry.py   # All 20+ model definitions
│   ├── trainer.py          # Training loop
│   ├── metrics.py          # Metric calculations
│   ├── explainer.py        # SHAP / LIME / feature importance
│   └── lstm_model.py       # Custom LSTM for time-series regression
│
├── preprocessing/
│   ├── analyzer.py         # Dataset profiling
│   ├── pipeline_gen.py     # Candidate pipeline generation
│   ├── executor.py         # Step-by-step execution engine
│   └── steps.py            # 15+ cleaning step implementations
│
└── frontend/
    └── src/
        ├── pages/          # Dashboard, Datasets, Preprocessing, Experiments, ExperimentDetail
        ├── components/     # Layout, Sidebar, ModelCompareCharts, DatasetInspector
        ├── context/        # AuthContext (JWT management)
        └── api/            # Axios client with auth headers
```

---

## Getting started

### With Docker (recommended)

```bash
git clone https://github.com/KrishDhebariya009/Ml-Studio.git
cd Ml-Studio
docker-compose up --build
```

- Frontend: `http://localhost:5173`
- Backend API: `http://localhost:5000`

### Local development

**Backend**
```bash
pip install -r requirements.txt
python app.py
```

**Frontend**
```bash
cd frontend
npm install
npm run dev
```

The backend defaults to SQLite, so no database setup needed for local runs.

---

## API overview

| Resource | Endpoints |
|---|---|
| Auth | `POST /register`, `POST /login`, `POST /logout`, `GET /me` |
| Datasets | `POST /datasets/upload`, `GET /datasets/`, `GET /datasets/<id>/analyze`, `DELETE /datasets/<id>` |
| Preprocessing | `POST /preprocess/generate`, `POST /preprocess/apply`, `GET /preprocessed/` |
| Experiments | `POST /experiments`, `POST /experiments/<id>/run`, `GET /experiments/<id>/results/compare` |
| Explanations | `POST /explain/<id>/shap`, `POST /explain/<id>/lime`, `POST /explain/<id>/predict`, `POST /explain/<id>/bias` |

All endpoints except `/register` and `/login` require a JWT bearer token.

---

## Models available

**Classification** — Logistic Regression, K-Nearest Neighbors, SVM, Decision Tree, Random Forest, Naive Bayes, XGBoost

**Regression** — Linear Regression, Ridge, Lasso, Decision Tree, Random Forest, SVR, XGBoost, LSTM (TensorFlow)

**Clustering** — K-Means, DBSCAN, Agglomerative Clustering, Gaussian Mixture Model

---

## Preprocessing steps

Drop columns · Impute missing values (mean / median / mode / forward-fill) · Encode categoricals (one-hot / label / ordinal) · Remove duplicates · Scale features (Standard / MinMax / Robust / Normalizer) · Log transform · Outlier handling (IQR / Z-score) · Variance threshold · PCA · SelectKBest

Three pipeline strategies are auto-suggested based on dataset characteristics:
- **Conservative** — basic imputation + standard scaling
- **Robust** — handles outliers, applies log transforms on skewed columns
- **High-dimensional** — adds PCA when column count exceeds 100

---

## Explainability features

- **Global feature importance** — ranks which features matter most across all predictions
- **SHAP** — game-theoretic feature contributions for a specific input row
- **LIME** — local linear approximation to explain individual predictions
- **What-If tool** — plug in custom values, get an instant prediction from the trained model
- **Bias detection** — compares model accuracy across subgroups of a sensitive column

---

## Database schema

Seven tables: `users`, `token_blocklist`, `datasets`, `preprocessed_datasets`, `experiments`, `experiment_results`.

Large files (CSVs, trained `.pkl` models) are stored on disk. The database only holds paths, metadata, and metrics. Pipeline hashes prevent re-running identical cleaning steps.

---

## Security

- Passwords hashed with bcrypt
- JWT tokens expire after 1 hour; logout immediately blacklists the token
- All data queries are scoped to the authenticated user — no cross-user data access
- File uploads are sanitized and stored under per-user directories
- Environment secrets loaded from `.env` (never hardcoded)

---

## Known limitations

- Training runs synchronously — large datasets will block the API. A task queue (Celery + Redis) would be the right fix.
- No hyperparameter tuning UI yet; models train with default parameters.
- LSTM training is slow on CPU for large time-series datasets.

---

## License

MIT
