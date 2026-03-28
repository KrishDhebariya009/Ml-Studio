"""
PipelineGenerator

Given a dataset meta dict (from DatasetAnalyzer.compute_meta) and a
problem_type string, returns a list of 2–4 candidate pipeline dicts.

Each candidate:
{
    candidate_id : str,
    name         : str,
    summary      : str,
    pipeline     : [ {step_order, step_name, params}, ... ]
}
"""

from typing import Any


class PipelineGenerator:

    VALID_TYPES = {'classification', 'regression', 'clustering', 'not_sure'}

    # ------------------------------------------------------------------ #
    #  Public entry                                                        #
    # ------------------------------------------------------------------ #
    def generate(self, meta: dict, problem_type: str) -> list[dict[str, Any]]:
        pt = problem_type.lower().strip()
        if pt not in self.VALID_TYPES:
            raise ValueError(
                f"Invalid problem_type '{problem_type}'. "
                f"Must be one of: {sorted(self.VALID_TYPES)}"
            )
        return {
            'classification': self._classification,
            'regression':     self._regression,
            'clustering':     self._clustering,
            'not_sure':       self._not_sure,
        }[pt](meta)

    # ------------------------------------------------------------------ #
    #  Internal helpers                                                    #
    # ------------------------------------------------------------------ #
    def _n_numeric(self, meta):
        return len(meta.get('numeric_columns', []))

    def _n_cat(self, meta):
        return len(meta.get('categorical_columns', []))

    def _has_skewed(self, meta, thr=1.0):
        return any(abs(v) > thr for v in meta.get('skewness', {}).values())

    def _has_outliers(self, meta, thr=5.0):
        return any(v > thr for v in meta.get('outlier_rates', {}).values())

    def _est_post_encode_cols(self, meta, onehot_thr=8):
        """Rough estimate of column count after one-hot encoding."""
        base = self._n_numeric(meta)
        for card in meta.get('cardinality', {}).values():
            base += card if card <= onehot_thr else 1
        return base

    def _step(self, order, name, **params):
        return {'step_order': order, 'step_name': name, 'params': params}

    # ------------------------------------------------------------------ #
    #  Classification                                                      #
    # ------------------------------------------------------------------ #
    def _classification(self, meta: dict) -> list:
        candidates = []

        # ── A: Conservative ───────────────────────────────────────────
        p, o = [], 1
        p.append(self._step(o, 'drop_columns',
                             missing_threshold=0.5, drop_ids=True, drop_constants=True)); o += 1
        p.append(self._step(o, 'impute',
                             strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
        p.append(self._step(o, 'encode',
                             method='auto', onehot_threshold=8, freq_threshold=50)); o += 1
        p.append(self._step(o, 'scale', method='standard')); o += 1
        candidates.append({
            'candidate_id': 'clf_A',
            'name':    'Conservative',
            'summary': ('Drop >50% missing + ID cols, median/mode impute, '
                        'onehot(≤8)/freq(8–50)/hash(>50) encode, StandardScaler. '
                        'Safe and interpretable — recommended for small-medium datasets.'),
            'pipeline': p,
        })

        # ── B: Robust ─────────────────────────────────────────────────
        p, o = [], 1
        p.append(self._step(o, 'drop_columns',
                             missing_threshold=0.6, drop_ids=True, drop_constants=True)); o += 1
        p.append(self._step(o, 'impute',
                             strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
        if self._has_skewed(meta):
            p.append(self._step(o, 'log_transform', skewness_threshold=1.0)); o += 1
        if self._has_outliers(meta):
            p.append(self._step(o, 'outlier_handling',
                                 lower_pct=1, upper_pct=99, outlier_rate_threshold=5)); o += 1
        p.append(self._step(o, 'encode',
                             method='auto', onehot_threshold=8,
                             freq_threshold=50, hash_dims=16)); o += 1
        p.append(self._step(o, 'scale', method='robust')); o += 1
        top_k = min(50, max(5, self._n_numeric(meta) + self._n_cat(meta)))
        p.append(self._step(o, 'feature_selection',
                             k=top_k, target_col=meta.get('target_hint'))); o += 1
        candidates.append({
            'candidate_id': 'clf_B',
            'name':    'Robust',
            'summary': ('Drop >60% missing, log-transform skewed features, '
                        'winsorize outliers, freq/hash encode, RobustScaler, '
                        'SelectKBest top features. Best for noisy data with outliers.'),
            'pipeline': p,
        })

        # ── C: High-Dimensional (conditional) ─────────────────────────
        if self._est_post_encode_cols(meta) > 100 or self._n_cat(meta) > 10:
            p, o = [], 1
            p.append(self._step(o, 'drop_columns',
                                 missing_threshold=0.5, drop_ids=True, drop_constants=True)); o += 1
            p.append(self._step(o, 'impute',
                                 strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
            p.append(self._step(o, 'encode',
                                 method='auto', onehot_threshold=8, freq_threshold=50)); o += 1
            p.append(self._step(o, 'scale', method='standard')); o += 1
            p.append(self._step(o, 'dim_reduction', variance_pct=0.95)); o += 1
            candidates.append({
                'candidate_id': 'clf_C',
                'name':    'High-Dimensional + PCA',
                'summary': ('Conservative preprocessing then PCA retaining 95% variance. '
                            'Recommended when post-encoding feature count exceeds 100.'),
                'pipeline': p,
            })

        return candidates

    # ------------------------------------------------------------------ #
    #  Regression                                                          #
    # ------------------------------------------------------------------ #
    def _regression(self, meta: dict) -> list:
        candidates = []

        # ── A: Conservative ───────────────────────────────────────────
        p, o = [], 1
        p.append(self._step(o, 'drop_columns',
                             missing_threshold=0.5, drop_ids=True, drop_constants=True)); o += 1
        p.append(self._step(o, 'impute',
                             strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
        if self._has_skewed(meta):
            p.append(self._step(o, 'log_transform', skewness_threshold=1.0)); o += 1
        p.append(self._step(o, 'encode',
                             method='auto', onehot_threshold=8, freq_threshold=50)); o += 1
        p.append(self._step(o, 'scale', method='standard')); o += 1
        candidates.append({
            'candidate_id': 'reg_A',
            'name':    'Conservative',
            'summary': ('Drop >50% missing + IDs, median impute, log-transform skewed '
                        'features, onehot/freq encode, StandardScaler. '
                        'Best for well-behaved regression data.'),
            'pipeline': p,
        })

        # ── B: Robust ─────────────────────────────────────────────────
        p, o = [], 1
        p.append(self._step(o, 'drop_columns',
                             missing_threshold=0.6, drop_ids=True, drop_constants=True)); o += 1
        p.append(self._step(o, 'impute',
                             strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
        p.append(self._step(o, 'log_transform', skewness_threshold=0.75)); o += 1
        if self._has_outliers(meta):
            p.append(self._step(o, 'outlier_handling',
                                 lower_pct=1, upper_pct=99, outlier_rate_threshold=5)); o += 1
        p.append(self._step(o, 'encode',
                             method='auto', onehot_threshold=8,
                             freq_threshold=50, hash_dims=16)); o += 1
        p.append(self._step(o, 'scale', method='robust')); o += 1
        p.append(self._step(o, 'variance_threshold', threshold=0.01)); o += 1
        candidates.append({
            'candidate_id': 'reg_B',
            'name':    'Robust',
            'summary': ('Drop >60% missing, aggressive log-transform (|skew|>0.75), '
                        'winsorize outliers, freq/hash encode, RobustScaler, '
                        'remove low-variance features. For heavy-tailed data.'),
            'pipeline': p,
        })

        # ── C: High-Dimensional (conditional) ─────────────────────────
        if self._est_post_encode_cols(meta) > 150 or self._n_cat(meta) > 10:
            p, o = [], 1
            p.append(self._step(o, 'drop_columns',
                                 missing_threshold=0.5, drop_ids=True, drop_constants=True)); o += 1
            p.append(self._step(o, 'impute',
                                 strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
            p.append(self._step(o, 'encode',
                                 method='auto', onehot_threshold=8, freq_threshold=50)); o += 1
            p.append(self._step(o, 'scale', method='standard')); o += 1
            p.append(self._step(o, 'dim_reduction', variance_pct=0.95)); o += 1
            candidates.append({
                'candidate_id': 'reg_C',
                'name':    'High-Dimensional + PCA',
                'summary': ('Conservative preprocessing then PCA (95% variance). '
                            'For high-dimensional regression with many encoded features.'),
                'pipeline': p,
            })

        return candidates

    # ------------------------------------------------------------------ #
    #  Clustering                                                          #
    # ------------------------------------------------------------------ #
    def _clustering(self, meta: dict) -> list:
        candidates = []

        # ── A: Standard ───────────────────────────────────────────────
        pca_n_A = max(2, min(20, self._n_numeric(meta) // 2 or 10))
        scale_A = 'robust' if self._has_outliers(meta) else 'standard'
        p, o = [], 1
        p.append(self._step(o, 'drop_columns',
                             missing_threshold=0.5, drop_ids=True, drop_constants=True)); o += 1
        p.append(self._step(o, 'impute',
                             strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
        p.append(self._step(o, 'encode',
                             method='auto', onehot_threshold=5, freq_threshold=50)); o += 1
        p.append(self._step(o, 'scale', method=scale_A)); o += 1
        p.append(self._step(o, 'dim_reduction', n_components=pca_n_A)); o += 1
        candidates.append({
            'candidate_id': 'clu_A',
            'name':    'Standard Clustering',
            'summary': (f'Drop IDs + missing, median/mode impute, freq encode, '
                        f'{scale_A} scale, PCA → {pca_n_A} components. '
                        f'General-purpose clustering preprocessing.'),
            'pipeline': p,
        })

        # ── B: Aggressive Dimensionality Reduction ────────────────────
        pca_n_B = max(2, min(10, self._n_numeric(meta) // 3 or 5))
        p, o = [], 1
        p.append(self._step(o, 'drop_columns',
                             missing_threshold=0.5, drop_ids=True, drop_constants=True)); o += 1
        p.append(self._step(o, 'impute',
                             strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
        p.append(self._step(o, 'encode',
                             method='auto', onehot_threshold=4,
                             freq_threshold=30, hash_dims=16)); o += 1
        p.append(self._step(o, 'scale', method='minmax')); o += 1
        p.append(self._step(o, 'dim_reduction', n_components=pca_n_B)); o += 1
        p.append(self._step(o, 'normalize', norm='l2')); o += 1
        candidates.append({
            'candidate_id': 'clu_B',
            'name':    'Aggressive Dimensionality Reduction',
            'summary': (f'Strong PCA to {pca_n_B} dims, MinMaxScaler, L2 row normalize. '
                        f'Best for visualisable clusters or very high-cardinality data.'),
            'pipeline': p,
        })

        # ── C: Feature-Preserve ───────────────────────────────────────
        p, o = [], 1
        p.append(self._step(o, 'drop_columns',
                             missing_threshold=0.7, drop_ids=True, drop_constants=True)); o += 1
        p.append(self._step(o, 'impute',
                             strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
        p.append(self._step(o, 'encode',
                             method='frequency', onehot_threshold=5, freq_threshold=50)); o += 1
        p.append(self._step(o, 'variance_threshold', threshold=0.01)); o += 1
        p.append(self._step(o, 'scale', method='standard')); o += 1
        p.append(self._step(o, 'dim_reduction', variance_pct=0.90)); o += 1
        candidates.append({
            'candidate_id': 'clu_C',
            'name':    'Feature-Preserve',
            'summary': ('Minimal column dropping (>70% missing only), frequency encode, '
                        'variance threshold, StandardScaler, PCA 90% variance. '
                        'For stable clusters on original feature space.'),
            'pipeline': p,
        })

        return candidates

    # ------------------------------------------------------------------ #
    #  Not Sure — one candidate per task type + a balanced option         #
    # ------------------------------------------------------------------ #
    def _not_sure(self, meta: dict) -> list:
        clf = self._classification(meta)
        reg = self._regression(meta)
        clu = self._clustering(meta)

        candidates = []

        # take first candidate of each family and re-label
        for raw, cid, label in [
            (clf[0], 'ns_clf', '[Classification]'),
            (reg[0], 'ns_reg', '[Regression]'),
            (clu[0], 'ns_clu', '[Clustering]'),
        ]:
            c = dict(raw)
            c['candidate_id'] = cid
            c['name']    = f"{label} {c['name']}"
            c['summary'] = f"(Use if {label.lower().strip('[]')}) " + c['summary']
            candidates.append(c)

        # balanced general-purpose
        p, o = [], 1
        p.append(self._step(o, 'drop_columns',
                             missing_threshold=0.5, drop_ids=True, drop_constants=True)); o += 1
        p.append(self._step(o, 'impute',
                             strategy_numeric='median', strategy_categorical='most_frequent')); o += 1
        p.append(self._step(o, 'encode',
                             method='auto', onehot_threshold=6, freq_threshold=40)); o += 1
        p.append(self._step(o, 'scale', method='robust')); o += 1
        candidates.append({
            'candidate_id': 'ns_balanced',
            'name':    '[Balanced] General Purpose',
            'summary': ('Moderate settings suitable for any task. '
                        'Good starting point when the problem type is truly unknown.'),
            'pipeline': p,
        })

        return candidates
