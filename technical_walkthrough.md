# ML Studio: Deep Technical Walkthrough

This guide breaks down the actual backend engineering logic, file interactions, function roles, and workflows to give you complete authoritative knowledge of the codebase for your viva or development work.

---

## 1. `app.py`: The Application Kernel
`app.py` operates as the central nervous system. It does not perform Machine Learning by itself; rather, it coordinates the entire ecosystem.

**Key Functions & Roles:**
* `create_app()`: 
  * Loads the environment configuration (like where `DATABASE_URL` is).
  * **CORS Binding**: `CORS(app, origins=["http://localhost:5173"])` is called here. This physically connects the Frontend (React, running on Vite port 5173) to the Backend (Flask, running on 5000), preventing the browser from blocking requests.
  * **Factory Pattern**: It mounts independent Blueprints using `app.register_blueprint()` (e.g. `auth_bp`, `preprocess_bp`).
* **JWT Functions (`@jwt.expired_token_loader`, etc.)**: 
  * These specific decorators intercept every API request that has an `Authorization` header. If a token is expired or altered, these functions explicitly block the request and return a `401 Unauthorized` JSON before the request can reach the ML blueprints.

---

## 2. `preprocess.py`: Intelligent Cleaning Generation
The preprocessing blueprint does not just blind-impute values. It reads metadata to intelligently construct a Python JSON instruction pipeline.

**Flow of `/preprocess/generate`:**
1. User provides a `dataset_id`.
2. Flask reads the CSV and calculates physical metadata: counts missing values, identifies numbers vs text using `DatasetAnalyzer.compute_meta(df)`.
3. It passes this data to `PipelineGenerator().generate(meta, problem_type)`.

**How does Pipeline Generator Suggest Steps? (Inside `pipeline_gen.py`)**
The generator checks conditional rules:
* **For Classification (`_classification` function)**:
  * It returns an array of "candidate" JSONs. 
  * *Conservative Candidate*: Hard-coded to apply median imputation and Standard Scaling.
  * *Robust Candidate*: It calls `self._has_skewed(meta)` and `self._has_outliers(meta)`. If the raw data shows extreme variables > 5.0, it dynamically injects `log_transform` and `outlier_handling` steps into the JSON response natively!
  * *High-Dimensional*: If it calculates columns > 100 via `self._est_post_encode_cols(meta)`, it automatically injects a PCA `dim_reduction` step to shrink data.
* **For Regression (`_regression` function)**: Similar to Classification, but applies a `variance_threshold` step since regression struggles heavily with zero-variance features.
* **For Clustering (`_clustering` function)**: It intentionally drops target columns, uses `minmax` scaling exclusively, and applies highly aggressive PCA (down to 2 or 3 components) to ensure the frontend can easily view clusters on a 2D/3D scatter plot.

---

## 3. `experiments.py`: ML Training Orchestration
Training ML happens in two strictly separate phases to prevent the website from freezing.

**Phase 1: Experiment Creation (`/experiments` POST)**
* **Function API:** `create_experiment()`
* **What happens:** The user passes raw settings `{"preprocessed_id": 1, "selected_models": ["RandomForest", "SVM"]}`. Flask ONLY inserts a new row into the `experiments` database table. The status is set to `"created"`. **Zero model training happens here.** It returns the `experiment_id` instantly.

**Phase 2: Execution (`/experiments/<id>/run` POST)**
* **Function API:** `run_experiment(exp_id)` -> which invokes `run_supervised(ctx)` in `ml/trainer.py`.
* **What happens:**
  1. **Loading Data**: `_load_df(ctx["file_path"])` reads the physically stored CSV in `/preprocessed` folder.
  2. **Splitting Data**: `train_test_split()` slices the dataset (e.g. 80% to `X_train`, 20% to `X_test`).
  3. **Looping Models**: It iterates through the array of chosen models.
     * Starts a timer: `t0 = time.perf_counter()`.
     * Invokes `model.fit(X_train, y_train)` directly training the Scikit-Learn logic.
     * Invokes `model.predict(X_test)` to test answers against hidden `y_test`.
     * Derives Accuracy (F1, R2).
  4. **Joblib Serialization**: Crucially, it takes the heavy ML object in memory, runs `joblib.dump(model, abs_path)`, and permanently writes a `.pkl` format file to the `/saved_models` folder.
  5. The Database `ExperimentResult` table is updated with paths to these `.pkl` files.

---

## 4. `explain.py`: XAI (Explainable AI Engine)
When a user wants to probe why the model behaved the way it did, `explain.py` jumps in. This blueprint entirely reads the *already saved* `.pkl` files and does not perform re-training.

* **`/explain/<id>/features` (GET)**: 
  * *Functionality*: Returns exactly `min`, `max`, `median`, and `mean` for every column.
  * *Purpose*: The frontend uses this API to render interactive sliders so the user knows the exact minimums/maximums allowed for typing custom data.
  
* **`/explain/<id>/predict` (POST) — The What-If Tool**:
  * *Input Required*: A JSON object with custom values matching the feature names: `{"row": {"Age": 25, "LoanCount": 3}}`.
  * *Logic*: Flask parses to NumPy array `_row_from_body()`. It calls `joblib.load()` to instantly boot the `.pkl` model, feeds the custom numpy array into `model.predict()`, and returns exactly what the AI states!

* **`/explain/<id>/shap` & `/lime` (POST)**:
  * *Input Required*: Single row of custom data `{"row": {...}}`.
  * *Logic*: Invokes SHAP/LIME game-theory libraries to mathematically perturb that single row. SHAP computes universal feature effects, whereas LIME draws a tiny line through data locally to figure out why the user's specific row got that prediction.

* **`/explain/<id>/bias` (POST)**:
  * *Input Required*: The column to check, e.g., `{"sensitive_col": "Gender"}`.
  * *Logic*: The codebase loops the hidden test data. It splits predictions grouping by unique values in "Gender" (Male/Female/Other). It measures accuracy per group natively. If it detects continuous numbers (e.g., Age) with >10 distinct values instead of text labels, the function uses pandas `pd.qcut` internally to mathematically bin ages into "Q1, Q2, Q3, Q4" quartiles so bias can still be measured accurately.

---

## 5. Database Logic & Connections
The system uses **SQLite** natively (or **PostgreSQL** in Docker), controlled via **SQLAlchemy**.

**How are databases actually connected?**
* Relationships are physical linked-lists via `db.ForeignKey()`.
* e.g. `PreprocessedDataset.dataset_id = db.Column(db.Integer, db.ForeignKey('datasets.id'))`. 
* When a user loads an experiment dashboard, Flask performs a `JOIN` operation to gather all sub-results instantly rather than querying fifty times separately.
* **Storage Distinction**: For performance, massive Megabytes of CSV data and Models are **NEVER saved into the database cells**. The data remains strictly as physical files on the OS hard drive. The database merely stores the URL/Path string (`datasets/2/fraud_data.csv`) holding the pointer to locate it securely! 

---

## 6. Frontend to Backend Mechanics
The Frontend explicitly binds to the Python backend via asynchronous **REST APIs**.
1. When a user creates an action, React uses standard `fetch()` or `axios`.
2. React packs the data as `{ "name": "Model 1", "problem_type": "classification" }` and attaches the user's JWT Key into the `Authorization: Bearer <token>` HTTP Header.
3. The Flask Server accepts this, its Blueprint decodes the JWT magically checking the DB, routes logic, and spits a JSON back.
4. React awaits the JSON and surgically redraws the dashboard components using `useState` dependencies natively, completely independently of Flask's internal environment.
