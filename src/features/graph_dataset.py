"""Build the spatio-temporal tensors an ST-GNN consumes.

Crucial difference from the LSTM dataset: one *sample* is a time window
covering **every** segment at once, not a single segment's history. The LSTM
gets ~127k samples out of 36 time bins because each segment counts separately;
the ST-GNN gets 28. Same data, three orders of magnitude fewer training
examples. That is the price of modelling the roads jointly.

Windows are not materialised -- a (samples, window, nodes, features) array is
mostly duplicated data. The (T, N) series is stored once and windows are sliced
at batch time.

Run:  python -m src.features.graph_dataset
Writes: data/processed/graph_dataset_<tier>.npz
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from src.config import CONFIG, data_path
from src.features.dataset import (chronological_split, fill_short_gaps,
                                  load_matrix, select_segments, split_by_day,
                                  time_features)
from src.graph.build_graph import build_edge_index


def subgraph_for(seg_ids: list[str], respect_oneway: bool) -> np.ndarray:
    """Edge index over exactly these segments, in exactly this order.

    Reordering segments.parquet to match the matrix columns keeps node index i
    meaning the same road in the features and in the graph -- getting this
    wrong silently trains the model on a scrambled city.
    """
    segs = pd.read_parquet(data_path("network", "segments.parquet"),
                           columns=["seg_id", "from_node", "to_node", "oneway"])
    missing = set(seg_ids) - set(segs["seg_id"])
    if missing:
        raise KeyError(f"{len(missing)} matrix segments absent from segments.parquet")
    segs = segs.set_index("seg_id").loc[seg_ids].reset_index()
    return build_edge_index(segs, respect_oneway)


def main() -> None:
    cfg = CONFIG["features"]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="core")
    ap.add_argument("--window", type=int, default=cfg["window"])
    ap.add_argument("--horizon", type=int, default=cfg["horizon"])
    ap.add_argument("--min-coverage", type=float, default=cfg["min_segment_coverage"])
    ap.add_argument("--split-by", default="day", choices=["day", "index"],
                    help="hold out whole local days (default) or a trailing fraction")
    ap.add_argument("--test-days", type=int, default=1)
    ap.add_argument("--val-days", type=int, default=0,
                    help="0 = carve validation from the tail of train instead")
    args = ap.parse_args()

    m = load_matrix(args.tier)
    m = m[m.notna().any(axis=1)]
    m = select_segments(m, args.min_coverage)
    filled, observed = fill_short_gaps(m, cfg["max_gap_bins"])

    values = filled.to_numpy(dtype=np.float32)          # (T, N)
    tfeat = time_features(filled.index, CONFIG["city"]["timezone"])
    T, N = values.shape

    # Bins with no observations anywhere were dropped upstream, so adjacent
    # rows are NOT necessarily adjacent in time. Carry the real timestamps so
    # windows can be checked for continuity.
    ts_epoch = (filled.index.tz_convert("UTC").tz_localize(None)
                .to_numpy().astype("datetime64[s]").astype("int64"))

    if args.split_by == "day":
        labels = split_by_day(filled.index, CONFIG["city"]["timezone"],
                              args.test_days, args.val_days)
        # Collection is uneven -- recent days hold far more bins than early
        # ones -- so spending a whole day on validation can starve training.
        # The test day is what must span a full daily cycle; validation only
        # drives early stopping, so carve it from the tail of train instead.
        if args.val_days == 0:
            train_bins = np.flatnonzero(labels == 0)
            n_val = int(len(train_bins) * cfg["val_frac"])
            if n_val:
                labels[train_bins[-n_val:]] = 1
        tr = np.flatnonzero(labels == 0)
        days = filled.index.tz_convert(CONFIG["city"]["timezone"]).normalize()
        print(f"\nday-wise split over {len(pd.unique(days))} days: "
              f"train {(labels==0).sum()} / val {(labels==1).sum()} / "
              f"test {(labels==2).sum()} bins")
    else:
        s_tr, _, _ = chronological_split(T, cfg["val_frac"], cfg["test_frac"])
        labels = np.full(T, 2, dtype=np.int8)
        labels[s_tr] = 0
        s_va = chronological_split(T, cfg["val_frac"], cfg["test_frac"])[1]
        labels[s_va] = 1
        tr = np.flatnonzero(labels == 0)

    mu = np.nanmean(values[tr], axis=0)
    sd = np.nanstd(values[tr], axis=0)
    sd[~np.isfinite(sd) | (sd < 1e-3)] = 1.0
    mu[~np.isfinite(mu)] = np.nanmean(values[tr])
    scaled = np.nan_to_num((values - mu) / sd, nan=0.0)

    seg_ids = [str(c) for c in filled.columns]
    edge_index = subgraph_for(seg_ids, CONFIG["graph"]["respect_oneway"])

    deg = np.bincount(edge_index[0], minlength=N) if edge_index.size else np.zeros(N)
    print(f"\ngraph over the modelled segments:")
    print(f"  nodes {N:,}  edges {edge_index.shape[1]:,}  "
          f"mean out-degree {deg.mean():.2f}  isolated {(deg == 0).sum():,}")

    # A window belongs to a split only if every bin it touches -- inputs and
    # targets -- carries that split's label, AND the bins are actually
    # consecutive in time.
    #
    # Without the time check a "window" can stitch last night's peak onto this
    # morning and present it to the model as consecutive 15-minute steps.
    # Measured on this dataset before the check existed: 0 of 414 windows were
    # contiguous, with gaps up to 141 hours. The model was learning temporal
    # structure from sequences that had none.
    #
    # The tolerance matches the interpolation policy: a gap the gap-filler
    # would have bridged is acceptable, anything longer is a collection outage.
    span = args.window + args.horizon
    max_gap_s = (cfg["max_gap_bins"] + 1) * CONFIG["processing"]["resample_min"] * 60

    def starts(label: int) -> np.ndarray:
        out = []
        for s in range(T - span + 1):
            if not (labels[s:s + span] == label).all():
                continue
            if (np.diff(ts_epoch[s:s + span]) > max_gap_s).any():
                continue
            out.append(s)
        return np.array(out, dtype=int)

    idx = {"train": starts(0), "val": starts(1), "test": starts(2)}
    dropped = (T - span + 1) - sum(len(v) for v in idx.values())
    print(f"\nwindow continuity: max gap {max_gap_s // 60} min; "
          f"{dropped} candidate windows rejected for straddling a gap")
    print(f"\nsamples (one per time window, all {N:,} nodes each):")
    for k, v in idx.items():
        print(f"  {k:<5}: {len(v):>5}")

    total = sum(len(v) for v in idx.values())
    if total < 100:
        per_day = 42     # core polls/day at the configured schedule
        need_bins = 100 + args.window + args.horizon
        print(f"\n  Only {total} samples. An ST-GNN cannot learn from this: each")
        print(f"  sample is one snapshot of the whole city, so samples scale with")
        print(f"  TIME, not with segment count. You need ~{need_bins} bins "
              f"(~{need_bins / per_day:.0f} days at full uptime), you have {T}.")

    path = data_path("processed", f"graph_dataset_{args.tier}.npz")
    # Bin timestamps travel with the data: without them a forecast cannot say
    # what moment it is anchored to, and "in 60 minutes" silently means
    # "60 minutes after whenever this file was last built".
    np.savez_compressed(
        path, values=scaled, observed=observed, tfeat=tfeat, mu=mu, sd=sd,
        edge_index=edge_index, seg_ids=np.array(seg_ids, dtype=object),
        window=args.window, horizon=args.horizon, ts_epoch=ts_epoch,
        idx_train=idx["train"], idx_val=idx["val"], idx_test=idx["test"],
        bin_minutes=CONFIG["processing"]["resample_min"])
    print(f"\nWrote {path}")
    print(f"  values {scaled.shape}  tfeat {tfeat.shape}  "
          f"edge_index {edge_index.shape}")


if __name__ == "__main__":
    main()
