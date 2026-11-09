"""Turn a trained model into live per-segment speed forecasts.

This is the bridge between the models and the rest of the system: the router
and the dashboard need `seg_id -> speed in 60 minutes`, not tensors.

Predictions are only as fresh as the last pipeline run, because the input
window is read from the preprocessed matrix. Refresh with:

    python -m src.data.aggregate --tier core
    python -m src.features.graph_dataset --tier core --test-days 2

Run:  python -m src.models.predict
      python -m src.models.predict --model stgcn
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd
import torch

from src.config import CONFIG, data_path
from src.models.graph_models import GraphForecaster, build_operators
from src.models.lstm import SpeedForecaster

# name -> (family, kwargs). Mirrors the benchmark ladder.
ARCHITECTURES = {
    "lstm":       ("sequence", {"cell": "lstm"}),
    "gru":        ("sequence", {"cell": "gru"}),
    "stgcn":      ("graph", {"spatial": "gcn", "temporal": "tcn"}),
    "dcrnn_lite": ("graph", {"spatial": "diffusion", "temporal": "gru"}),
    "gcn":        ("graph", {"spatial": "gcn", "temporal": "none"}),
    "gat":        ("graph", {"spatial": "gat", "temporal": "none"}),
}


def load_dataset(tier: str = "core") -> dict:
    path = data_path("processed", f"graph_dataset_{tier}.npz")
    if not path.exists():
        raise SystemExit(
            f"{path} missing. Run `python -m src.features.graph_dataset`.")
    return dict(np.load(path, allow_pickle=True))


def latest_window(d: dict) -> tuple[np.ndarray, int]:
    """The most recent temporally *contiguous* `window` bins, as (1, W, N, F).

    Rows of the matrix are not necessarily adjacent in time -- bins with no
    observations anywhere are dropped upstream. Taking the last `window` rows
    blindly can therefore splice last night onto this morning and feed it to
    the model as consecutive steps. This walks backwards to the most recent
    run of bins that are genuinely consecutive.

    Returns the input and the index of its last bin, so callers can report
    what moment the forecast extends from.
    """
    values, tfeat = d["values"], d["tfeat"]
    window = int(d["window"])
    T, N = values.shape
    if T < window:
        raise SystemExit(f"only {T} bins available, need {window}")

    end = T                                   # exclusive
    if "ts_epoch" in d:
        from src.config import CONFIG
        max_gap = ((CONFIG["features"]["max_gap_bins"] + 1)
                   * int(d["bin_minutes"]) * 60)
        ts = d["ts_epoch"].astype(np.int64)
        for stop in range(T, window - 1, -1):
            if (np.diff(ts[stop - window:stop]) <= max_gap).all():
                end = stop
                break
        else:
            raise SystemExit(
                f"No run of {window} consecutive bins (max gap "
                f"{max_gap // 60} min) exists yet. Collect a longer "
                f"uninterrupted stretch, or shorten features.window.")
        if end != T:
            skipped = (ts[T - 1] - ts[end - 1]) // 60
            print(f"  most recent bins straddle a collection gap; "
                  f"anchoring {skipped} min earlier")

    v = values[end - window:end][:, :, None]
    tf = np.repeat(tfeat[end - window:end][:, None, :], N, axis=1)
    return np.concatenate([v, tf], axis=2)[None].astype(np.float32), end - 1


def build_model(name: str, d: dict, device: str) -> tuple[torch.nn.Module, tuple]:
    family, kwargs = ARCHITECTURES[name]
    n_feat = 1 + d["tfeat"].shape[1]
    horizon, window = int(d["horizon"]), int(d["window"])
    N = d["values"].shape[1]
    cfg = CONFIG["training"]

    if family == "sequence":
        model = SpeedForecaster(n_feat, horizon, cfg["hidden_size"],
                                cfg["num_layers"], cfg["dropout"],
                                kwargs["cell"]).to(device)
        return model, ()

    ops = build_operators(d["edge_index"], N, kwargs["spatial"], device)
    model = GraphForecaster(n_feat, horizon, hidden=32, layers=2,
                            dropout=cfg["dropout"], window=window,
                            **kwargs).to(device)
    return model, ops


def predict(name: str, tier: str = "core", device: str | None = None) -> pd.DataFrame:
    """seg_id -> predicted speed at each horizon step, in km/h."""
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    d = load_dataset(tier)
    mu, sd = d["mu"], d["sd"]
    seg_ids = [str(s) for s in d["seg_ids"]]
    horizon = int(d["horizon"])
    bin_min = int(d["bin_minutes"])

    weights = data_path("processed", f"production_{name}_{tier}.pt")
    if not weights.exists():
        raise SystemExit(
            f"{weights} missing. Train it with "
            f"`python -m src.models.production --model {name}`.")

    model, ops = build_model(name, d, device)
    model.load_state_dict(torch.load(weights, map_location=device)["state_dict"])
    model.eval()

    X, last_bin = latest_window(d)
    family, _ = ARCHITECTURES[name]
    with torch.no_grad():
        if family == "sequence":
            # Sequence models see one segment at a time.
            xb = torch.from_numpy(X[0].transpose(1, 0, 2)).to(device)
            pred = model(xb).cpu().numpy()                 # (N, horizon)
        else:
            pred = model(torch.from_numpy(X).to(device), *ops)[0].cpu().numpy()

    # Nothing constrains the model's output to be physical, and unscaling can
    # push a low prediction below zero. A negative speed would become a
    # negative travel time in the router.
    kmh = np.clip(pred * sd[:, None] + mu[:, None], 0.0, None)
    out = pd.DataFrame({"seg_id": seg_ids})
    for h in range(horizon):
        out[f"pred_{(h + 1) * bin_min}min"] = kmh[:, h].round(1)

    # Stamp the moment these predictions extend from. Forecasts are only as
    # fresh as the last pipeline run, and a "60 minutes ahead" layer that is
    # silently anchored to yesterday would be worse than no layer at all.
    if "ts_epoch" in d:
        anchor = pd.Timestamp(int(d["ts_epoch"][last_bin]), unit="s", tz="UTC")
        out["anchor_utc"] = anchor.isoformat()
        out["stale_min"] = int(
            (pd.Timestamp.now(tz="UTC") - anchor).total_seconds() // 60)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default="lstm", choices=list(ARCHITECTURES))
    ap.add_argument("--tier", default="core")
    args = ap.parse_args()

    out = predict(args.model, args.tier)
    path = data_path("processed", f"forecast_{args.tier}.parquet")
    out.to_parquet(path, index=False)

    cols = [c for c in out.columns if c.startswith("pred_")]
    print(f"{args.model} forecast for {len(out):,} segments")
    print(out[cols].describe().round(1).to_string())
    print(f"\nWrote {path}")


if __name__ == "__main__":
    main()
