"""Classical baselines: linear regression, random forest, gradient boosting.

These see exactly the same data as the LSTM -- the window is flattened from
(6 steps x 6 features) into 36 columns -- so the comparison isolates the model
rather than the features.

Worth expecting: on a short series like this, boosted trees usually beat deep
sequence models. Deep models need many distinct *timestamps* to pay for their
parameters, and this dataset has tens, not thousands. If XGBoost wins here that
is a statement about dataset size, not about architectures.
"""
from __future__ import annotations

import numpy as np

from src.models.train import metrics


def flatten_windows(X: np.ndarray) -> np.ndarray:
    """(samples, window, features) -> (samples, window*features)."""
    return X.reshape(X.shape[0], -1)


def fully_observed(mask: np.ndarray) -> np.ndarray:
    """Rows where every horizon step is real.

    Classical regressors have no masked loss, so partially observed targets
    would have to be imputed -- which teaches the model the imputation.
    """
    return mask.all(axis=1)


def fit_predict(name: str, Xtr: np.ndarray, ytr: np.ndarray,
                Xte: np.ndarray, seed: int = 42, max_train: int = 150_000,
                n_jobs: int = -1) -> np.ndarray | None:
    """Train one classical model and predict the test split."""
    from sklearn.linear_model import Ridge
    from sklearn.multioutput import MultiOutputRegressor

    # Tree ensembles on 345k x 36 are slow and gain little from the tail.
    if len(Xtr) > max_train:
        rng = np.random.default_rng(seed)
        keep = rng.choice(len(Xtr), max_train, replace=False)
        Xtr, ytr = Xtr[keep], ytr[keep]

    if name == "linear":
        model = Ridge(alpha=1.0)
    elif name == "random_forest":
        from sklearn.ensemble import RandomForestRegressor
        model = RandomForestRegressor(
            n_estimators=120, max_depth=14, min_samples_leaf=5,
            n_jobs=n_jobs, random_state=seed)
    elif name == "xgboost":
        try:
            from xgboost import XGBRegressor
        except ImportError:
            print("  xgboost not installed — skipping (pip install xgboost)")
            return None
        model = MultiOutputRegressor(XGBRegressor(
            n_estimators=400, max_depth=6, learning_rate=0.08,
            subsample=0.8, colsample_bytree=0.8, tree_method="hist",
            random_state=seed, n_jobs=n_jobs))
    else:
        raise ValueError(f"unknown model {name!r}")

    model.fit(Xtr, ytr)
    return model.predict(Xte)


def run_classical(d: dict, mu: np.ndarray, sd: np.ndarray,
                  models: tuple[str, ...] = ("linear", "random_forest", "xgboost"),
                  score_split: str = "test") -> dict[str, dict]:
    """Fit each classical model and score it on the same split as the rest."""
    Xtr = flatten_windows(d["X_train"])
    ytr, mtr = d["y_train"], d["ymask_train"]
    ok = fully_observed(mtr)
    Xtr, ytr = Xtr[ok], ytr[ok]
    print(f"  classical training rows (all targets observed): {ok.sum():,}/{len(ok):,}")

    Xte = flatten_windows(d[f"X_{score_split}"])
    yte, mte = d[f"y_{score_split}"], d[f"ymask_{score_split}"]
    seg = d[f"seg_{score_split}"].astype(int)

    out: dict[str, dict] = {}
    for name in models:
        pred = fit_predict(name, Xtr, ytr, Xte)
        if pred is None:
            continue
        out[name] = {"pred": pred, "metrics": metrics(pred, yte, mte, seg, mu, sd)}
        print(f"  {name:<14} MAE {out[name]['metrics']['mae']:.2f} km/h")
    return out
