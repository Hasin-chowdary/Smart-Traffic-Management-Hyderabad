"""Turn the speed matrix into supervised sequences for forecasting.

Three properties of this data drive the design:

  * **The grid is legitimately sparse.** Off-peak polls are hourly on a 20-min
    grid, so 2 of every 3 off-peak cells are empty *by design*. Those are
    interpolable. Cells missing because the collector was down are not.
  * **Every road has its own speed scale.** A 30 km/h arterial and a 90 km/h
    ring road both matter; z-scoring per segment stops the fast roads from
    dominating the loss.
  * **Only real observations may be scored.** Interpolated cells are allowed
    as model *input* but never as a target, so metrics stay honest.

Run:  python -m src.features.dataset
Writes: data/processed/dataset_<tier>.npz
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from src.config import CONFIG, data_path

# Time features, in this order, appended to the speed channel.
TIME_FEATURES = ["tod_sin", "tod_cos", "dow_sin", "dow_cos", "is_weekend"]


def load_matrix(tier: str | None) -> pd.DataFrame:
    suffix = f"_{tier}" if tier else ""
    path = data_path("processed", f"speed_matrix{suffix}.parquet")
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run `python -m src.data.aggregate"
            f"{' --tier ' + tier if tier else ''}` first.")
    m = pd.read_parquet(path)
    m.index = pd.to_datetime(m.index, utc=True)
    return m.sort_index()


def fill_short_gaps(m: pd.DataFrame, max_gap: int) -> tuple[pd.DataFrame, np.ndarray]:
    """Interpolate runs of <= max_gap missing bins; leave longer gaps missing.

    Returns the filled frame and a boolean mask of *genuinely observed* cells.
    """
    observed = m.notna().to_numpy()
    filled = m.interpolate(method="time", limit=max_gap, limit_area="inside")
    return filled, observed


def time_features(index: pd.DatetimeIndex, tz: str) -> np.ndarray:
    """Cyclical time-of-day and day-of-week, in *local* time.

    Local matters: rush hour is a property of Hyderabad's clock, not UTC.
    Sin/cos rather than raw hour so 23:40 and 00:00 are adjacent.
    """
    local = index.tz_convert(tz)
    tod = (local.hour * 60 + local.minute) / 1440.0
    dow = local.dayofweek.to_numpy()
    return np.column_stack([
        np.sin(2 * np.pi * tod), np.cos(2 * np.pi * tod),
        np.sin(2 * np.pi * dow / 7.0), np.cos(2 * np.pi * dow / 7.0),
        (dow >= 5).astype(float),
    ]).astype(np.float32)


def select_segments(m: pd.DataFrame, min_coverage: float) -> pd.DataFrame:
    cov = m.notna().mean(axis=0)
    keep = cov[cov >= min_coverage].index
    print(f"  segments with >={min_coverage:.0%} coverage: {len(keep):,}/{m.shape[1]:,}")
    return m[keep]


def chronological_split(n: int, val: float, test: float) -> tuple[slice, slice, slice]:
    """Split by time, never at random: shuffling would leak the future."""
    n_test = int(n * test)
    n_val = int(n * val)
    n_train = n - n_val - n_test
    return slice(0, n_train), slice(n_train, n_train + n_val), slice(n_train + n_val, n)


def split_by_day(index: pd.DatetimeIndex, tz: str, n_test_days: int = 1,
                 n_val_days: int = 1) -> np.ndarray:
    """Label each bin 0=train, 1=val, 2=test, holding out whole local days.

    A percentage split on a short series carves off a handful of *consecutive*
    bins, so the test set lands inside one narrow time-of-day band — measured
    here as tod_sin spanning [0.38, 0.54] against a training range of [-1, 1],
    with no weekend at all. Every model is then scored on a single moment, and
    time-of-day features become pure extrapolation. Holding out whole days
    gives a test set that spans a full daily cycle.
    """
    days = index.tz_convert(tz).normalize()
    uniq = sorted(pd.unique(days))
    if len(uniq) < n_test_days + max(n_val_days, 0) + 1:
        raise ValueError(
            f"need at least {n_test_days + n_val_days + 1} distinct days for a "
            f"day-wise split; the series covers {len(uniq)}")

    test_days = set(uniq[-n_test_days:])
    val_days = set(uniq[-(n_test_days + n_val_days):-n_test_days])
    labels = np.zeros(len(index), dtype=np.int8)
    for i, day in enumerate(days):
        if day in test_days:
            labels[i] = 2
        elif day in val_days:
            labels[i] = 1
    return labels


def make_windows(values: np.ndarray, observed: np.ndarray, tfeat: np.ndarray,
                 window: int, horizon: int, min_input_observed: float,
                 ts_epoch: np.ndarray | None = None, max_gap_s: int | None = None
                 ) -> tuple[np.ndarray, ...]:
    """Slide (window -> horizon) pairs over every segment.

    values/observed are (T, N). Output X is (samples, window, 1 + n_time_feats),
    y is (samples, horizon), y_mask marks which targets were truly observed.

    Rows are not necessarily adjacent in time -- empty bins are dropped before
    this point -- so windows spanning a collection outage are skipped when
    timestamps are supplied. Without that check a window can splice one
    evening onto the next morning and call them consecutive steps.
    """
    T, N = values.shape
    xs, ys, ms, seg_ids, t_ids = [], [], [], [], []

    for t in range(T - window - horizon + 1):
        if ts_epoch is not None and max_gap_s is not None:
            if (np.diff(ts_epoch[t:t + window + horizon]) > max_gap_s).any():
                continue
        xi = values[t:t + window]                      # (window, N)
        yi = values[t + window:t + window + horizon]   # (horizon, N)
        yo = observed[t + window:t + window + horizon]
        xo = observed[t:t + window]

        # Keep a sample only if its input is mostly real and at least one
        # target is real -- otherwise the model trains on its own interpolation.
        ok = (np.isfinite(xi).all(axis=0)
              & (xo.mean(axis=0) >= min_input_observed)
              & yo.any(axis=0))
        if not ok.any():
            continue
        idx = np.flatnonzero(ok)

        tf = np.repeat(tfeat[t:t + window][None, :, :], len(idx), axis=0)
        speed = xi[:, idx].T[:, :, None]               # (n_ok, window, 1)
        xs.append(np.concatenate([speed, tf], axis=2))
        ys.append(yi[:, idx].T)
        ms.append(yo[:, idx].T)
        seg_ids.append(idx)
        t_ids.append(np.full(len(idx), t + window))

    if not xs:
        raise RuntimeError(
            "No usable windows. Collect more data, or lower window/horizon.")
    # Targets outside the mask stay NaN otherwise, which silently poisons any
    # masked loss (NaN * 0 == NaN). The mask is what marks them invalid.
    y = np.nan_to_num(np.concatenate(ys).astype(np.float32), nan=0.0)
    return (np.concatenate(xs).astype(np.float32),
            y,
            np.concatenate(ms),
            np.concatenate(seg_ids),
            np.concatenate(t_ids))


def main() -> None:
    cfg = CONFIG["features"]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="core")
    ap.add_argument("--window", type=int, default=cfg["window"])
    ap.add_argument("--horizon", type=int, default=cfg["horizon"])
    ap.add_argument("--min-coverage", type=float, default=cfg["min_segment_coverage"])
    args = ap.parse_args()

    m = load_matrix(args.tier)
    print(f"matrix: {m.shape[0]} bins x {m.shape[1]:,} segments, "
          f"{m.notna().to_numpy().mean():.1%} observed")

    # Bins where nothing at all was collected are outages, not data.
    m = m[m.notna().any(axis=1)]
    print(f"  {m.shape[0]} bins with any observation")

    m = select_segments(m, args.min_coverage)
    filled, observed = fill_short_gaps(m, cfg["max_gap_bins"])
    print(f"  after gap fill: {np.isfinite(filled.to_numpy()).mean():.1%} usable")

    values = filled.to_numpy(dtype=np.float32)
    tfeat = time_features(filled.index, CONFIG["city"]["timezone"])

    # Per-segment z-score from the TRAIN slice only, so validation and test
    # cannot leak their statistics into the scaler.
    tr, va, te = chronological_split(len(values), cfg["val_frac"], cfg["test_frac"])
    mu = np.nanmean(values[tr], axis=0)
    sd = np.nanstd(values[tr], axis=0)
    sd[~np.isfinite(sd) | (sd < 1e-3)] = 1.0
    mu[~np.isfinite(mu)] = np.nanmean(values[tr])
    scaled = (values - mu) / sd

    # Window over the whole series, then assign each sample to a split by its
    # target time. Splitting the bins first and windowing inside each split
    # wastes window+horizon bins per boundary -- fatal on a short series.
    ts_epoch = (filled.index.tz_convert("UTC").tz_localize(None)
                .to_numpy().astype("datetime64[s]").astype("int64"))
    max_gap_s = (cfg["max_gap_bins"] + 1) * CONFIG["processing"]["resample_min"] * 60

    X, y, ymask, seg, t = make_windows(
        scaled, observed, tfeat, args.window, args.horizon,
        cfg["min_input_observed"], ts_epoch, max_gap_s)
    print(f"  {len(X):,} windows over the full series "
          f"(max gap {max_gap_s // 60} min)")

    n_bins = len(values)
    train_end, val_end = tr.stop, va.stop

    def in_split(lo: int, hi: int) -> np.ndarray:
        # Embargo: the whole window AND its targets must sit inside the split,
        # so no sample can see across a boundary.
        return (t - args.window >= lo) & (t + args.horizon <= hi)

    splits = {"train": in_split(0, train_end),
              "val": in_split(train_end, val_end),
              "test": in_split(val_end, n_bins)}

    out, empty = {}, []
    for name, sel in splits.items():
        out[f"X_{name}"], out[f"y_{name}"] = X[sel], y[sel]
        out[f"ymask_{name}"], out[f"seg_{name}"] = ymask[sel], seg[sel]
        print(f"  {name:<5}: {int(sel.sum()):>7,} samples")
        if not sel.any():
            empty.append(name)

    if empty:
        need = args.window + args.horizon
        frac = cfg["val_frac"] if "val" in empty else cfg["test_frac"]
        print(f"\n  NOTE: {', '.join(empty)} split(s) empty. Each split needs "
              f"{need} consecutive bins; at {frac:.0%} of the series that means "
              f"~{int(np.ceil(need / frac))} bins total, you have {n_bins}.")
        print("  Training will run, but held-out metrics need more collection.")

    path = data_path("processed", f"dataset_{args.tier}.npz")
    np.savez_compressed(
        path, mu=mu, sd=sd, window=args.window, horizon=args.horizon,
        seg_ids=np.array(filled.columns, dtype=object),
        bin_minutes=CONFIG["processing"]["resample_min"], **out)
    print(f"\nWrote {path}")
    print(f"  horizon = {args.horizon} bins = "
          f"{args.horizon * CONFIG['processing']['resample_min']} min ahead")


if __name__ == "__main__":
    main()
