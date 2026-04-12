"""
ml/lstm_model.py
----------------
Sklearn-compatible LSTM wrapper for time-series regression.

Core approach — per-window normalization:
  For each 10-day window [p1, p2, ..., p10] → predict p11:
    - Normalize the window relative to its own mean and std
    - LSTM sees relative price movement, not absolute price
    - After prediction, denormalize using the same window stats

  This completely removes distribution shift:
    - HDFC at ₹300 in 2001 → normalized same as HDFC at ₹2000 in 2020
    - Works across ALL companies and ALL time periods
    - Classic approach used in production LSTM stock models

Usage:
    model = LSTMRegressor()
    model.fit(X_train, y_train)
    preds = model.predict(X_test)
"""

import numpy as np

try:
    import tensorflow as tf
    from tensorflow.keras.models import Sequential
    from tensorflow.keras.layers import LSTM, Dense, Dropout
    from tensorflow.keras.callbacks import EarlyStopping
    _TF_AVAILABLE = True
except ImportError:
    _TF_AVAILABLE = False


class LSTMRegressor:
    """
    Stacked LSTM with per-window normalization — sklearn-compatible.

    Parameters
    ----------
    units   : neurons in first LSTM layer   (default 64)
    window  : look-back days                (default 10)
    epochs  : max training epochs           (default 100)
    batch   : mini-batch size               (default 32)
    dropout : dropout between LSTM layers   (default 0.2)
    patience: early-stopping patience       (default 10)
    verbose : Keras verbosity 0/1           (default 0)
    """

    def __init__(
        self,
        units:            int   = 64,
        window:           int   = 10,
        epochs:           int   = 100,
        batch:            int   = 32,
        dropout:          float = 0.2,
        patience:         int   = 10,
        max_train_samples:int   = 20000,
        verbose:          int   = 0,
    ):
        if not _TF_AVAILABLE:
            raise ImportError(
                "TensorFlow is required for LSTMRegressor. "
                "Install it with: pip install tensorflow"
            )
        self.units    = units
        self.window   = window
        self.epochs   = epochs
        self.batch    = batch
        self.dropout  = dropout
        self.patience = patience
        self.verbose  = verbose

        self.max_train_samples = max_train_samples

        self._model     = None
        self._close_idx = None   # column index of Close price in X
        self._context   = None   # last `window` raw Close prices from training

    # ── sklearn compatibility ─────────────────────────────────────────────────

    def get_params(self, deep=True):
        return dict(
            units=self.units, window=self.window, epochs=self.epochs,
            batch=self.batch, dropout=self.dropout,
            patience=self.patience, max_train_samples=self.max_train_samples,
            verbose=self.verbose,
        )

    def set_params(self, **params):
        for k, v in params.items():
            setattr(self, k, v)
        return self

    # ── helpers ───────────────────────────────────────────────────────────────

    def _find_close_col(self, X: np.ndarray, y: np.ndarray) -> int:
        """
        Find the column most correlated with y.
        For stock data this is always Close — consecutive prices are ~0.99 correlated.
        """
        corrs = []
        for j in range(X.shape[1]):
            col = X[:, j]
            if np.std(col) > 0:
                corrs.append(abs(float(np.corrcoef(col, y)[0, 1])))
            else:
                corrs.append(0.0)
        return int(np.argmax(corrs))

    def _build_model(self):
        tf.random.set_seed(42)
        model = Sequential([
            LSTM(self.units, return_sequences=True,
                 input_shape=(self.window, 1)),
            Dropout(self.dropout),
            LSTM(self.units // 2),
            Dropout(self.dropout),
            Dense(1),
        ])
        model.compile(optimizer="adam", loss="mse")
        return model

    def _build_sequences(self, prices: np.ndarray, targets: np.ndarray):
        """
        Build per-window normalized sequences for training.

        prices  : (N,) raw Close prices
        targets : (N,) raw Next_Day_Close values

        Returns
        -------
        Xs      : (N-window, window, 1) normalized sequences
        ys      : (N-window,)           normalized targets
        """
        Xs, ys = [], []
        for i in range(self.window, len(prices)):
            window_prices = prices[i - self.window: i]
            w_mean = float(np.mean(window_prices))
            w_std  = float(np.std(window_prices)) + 1e-8

            # normalize window and target with SAME stats
            x_norm = (window_prices - w_mean) / w_std
            y_norm = (targets[i] - w_mean) / w_std

            Xs.append(x_norm.reshape(-1, 1))
            ys.append(y_norm)

        return np.array(Xs, dtype=np.float32), np.array(ys, dtype=np.float32)

    def _predict_sequences(self, prices: np.ndarray, context: np.ndarray):
        """
        Predict on test prices using per-window normalization + denormalization.
        Builds ALL sequences first, then predicts in ONE batch call (fast).

        prices  : (M,) raw Close prices from test set
        context : (window,) last window prices from training set

        Returns predictions in ORIGINAL price scale.
        """
        full = np.concatenate([context, prices])   # (window + M,)
        M    = len(prices)

        Xs      = np.zeros((M, self.window, 1), dtype=np.float32)
        w_means = np.zeros(M, dtype=np.float32)
        w_stds  = np.zeros(M, dtype=np.float32)

        for i in range(M):
            window_prices  = full[i: i + self.window]
            w_mean         = float(np.mean(window_prices))
            w_std          = float(np.std(window_prices)) + 1e-8
            w_means[i]     = w_mean
            w_stds[i]      = w_std
            Xs[i, :, 0]    = (window_prices - w_mean) / w_std

        # Single batch prediction — no Python loop overhead
        preds_norm = self._model.predict(Xs, batch_size=512, verbose=0).flatten()

        # Denormalize each prediction with its own window stats
        return (preds_norm * w_stds + w_means).astype(np.float32)

    # ── public API ────────────────────────────────────────────────────────────

    def fit(self, X: np.ndarray, y: np.ndarray):
        X = np.array(X, dtype=np.float32)
        y = np.array(y, dtype=np.float32)

        # 1. Find Close price column
        self._close_idx = self._find_close_col(X, y)
        prices = X[:, self._close_idx]               # (N,)

        # 2. Store last window as context for predict()
        self._context = prices[-self.window:].copy()  # (window,)

        # 3. Build normalized sequences
        Xs, ys = self._build_sequences(prices, y)

        if len(Xs) == 0:
            raise ValueError(
                f"Not enough rows. Need > {self.window}, got {len(X)}."
            )

        # 4. Cap training sequences to max_train_samples (keeps last N — most recent)
        if len(Xs) > self.max_train_samples:
            Xs = Xs[-self.max_train_samples:]
            ys = ys[-self.max_train_samples:]

        # 5. Build and train
        self._model = self._build_model()

        self._model.fit(
            Xs, ys,
            epochs           = self.epochs,
            batch_size       = self.batch,
            validation_split = 0.1,
            callbacks        = [EarlyStopping(
                monitor="val_loss", patience=self.patience,
                restore_best_weights=True, verbose=0,
            )],
            shuffle = False,
            verbose = self.verbose,
        )
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        if self._model is None:
            raise RuntimeError("Call fit() before predict().")

        X      = np.array(X, dtype=np.float32)
        prices = X[:, self._close_idx]               # (M,)

        preds = self._predict_sequences(prices, self._context)

        # pad front if needed (shouldn't happen but safety net)
        pad = len(X) - len(preds)
        if pad > 0:
            preds = np.concatenate([np.full(pad, preds[0]), preds])

        return preds
