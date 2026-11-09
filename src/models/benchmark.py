"""Benchmark every model on one identical evaluation set.

The point of a model ladder is comparability, so everything here is built from
a single source (`graph_dataset_<tier>.npz`) and scored on exactly the same
windows, targets and mask. Sequence and classical models see each segment as
its own sample; graph models see whole-city snapshots. Same underlying data.

Ladder:
  persistence, historical average   trivial baselines
  linear, random forest, xgboost    classical, on the flattened window
  LSTM, GRU                         temporal only, no graph
  GCN, GAT                          spatial only, no history (ablations)
  STGCN                             temporal conv + graph conv
  DCRNN-lite                        GRU + bidirectional diffusion

Run:  python -m src.models.benchmark
      python -m src.models.benchmark --only lstm,gru,stgcn
"""
from __future__ import annotations

import argparse
import time

import numpy as np
import torch

from src.config import CONFIG, data_path
from src.models.classical import flatten_windows, fit_predict, fully_observed
from src.models.graph_models import GraphForecaster, build_operators
from src.models.lstm import SpeedForecaster, masked_mse
from src.models.train import baseline_persistence, metrics

# name -> (spatial, temporal)
GRAPH_MODELS = {
    "gcn":        ("gcn", "none"),
    "gat":        ("gat", "none"),
    "stgcn":      ("gcn", "tcn"),
    "dcrnn_lite": ("diffusion", "gru"),
}
SEQ_MODELS = {"lstm": "lstm", "gru": "gru"}
CLASSICAL = ("linear", "random_forest", "xgboost")


def node_samples(values, observed, tfeat, starts, window, horizon):
    """Per-segment samples: X (S*N, W, F), y (S*N, H), mask, seg index."""
    N = values.shape[1]
    F = 1 + tfeat.shape[1]
    if len(starts) == 0:      # e.g. no validation windows on a short series
        return (np.empty((0, window, F), np.float32),
                np.empty((0, horizon), np.float32),
                np.empty((0, horizon), bool), np.empty(0, int))
    xs, ys, ms, segs = [], [], [], []
    for s in starts:
        v = values[s:s + window][:, :, None]
        tf = np.repeat(tfeat[s:s + window][:, None, :], N, axis=1)
        xs.append(np.concatenate([v, tf], axis=2).transpose(1, 0, 2))
        ys.append(values[s + window:s + window + horizon].T)
        ms.append(observed[s + window:s + window + horizon].T)
        segs.append(np.arange(N))
    return (np.concatenate(xs).astype(np.float32),
            np.nan_to_num(np.concatenate(ys)).astype(np.float32),
            np.concatenate(ms), np.concatenate(segs))


def graph_samples(values, observed, tfeat, starts, window, horizon):
    """Whole-city samples: X (S, W, N, F), y (S, H, N), mask."""
    N = values.shape[1]
    xs, ys, ms = [], [], []
    for s in starts:
        v = values[s:s + window][:, :, None]
        tf = np.repeat(tfeat[s:s + window][:, None, :], N, axis=1)
        xs.append(np.concatenate([v, tf], axis=2))
        ys.append(values[s + window:s + window + horizon])
        ms.append(observed[s + window:s + window + horizon])
    return (np.stack(xs).astype(np.float32),
            np.nan_to_num(np.stack(ys)).astype(np.float32),
            np.stack(ms))


def train_sequence(cell, Xtr, ytr, mtr, Xva, yva, mva, horizon, cfg,
                   epochs, device):
    model = SpeedForecaster(Xtr.shape[2], horizon, cfg["hidden_size"],
                            cfg["num_layers"], cfg["dropout"], cell).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])
    ds = torch.utils.data.TensorDataset(torch.from_numpy(Xtr),
                                        torch.from_numpy(ytr),
                                        torch.from_numpy(mtr))
    dl = torch.utils.data.DataLoader(ds, batch_size=cfg["batch_size"], shuffle=True)

    best, bad, best_state = float("inf"), 0, None
    for _ in range(epochs):
        model.train()
        for xb, yb, mb in dl:
            opt.zero_grad()
            loss = masked_mse(model(xb.to(device)), yb.to(device), mb.to(device))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
        if len(Xva):
            model.eval()
            with torch.no_grad():
                pv = model(torch.from_numpy(Xva).to(device)).cpu().numpy()
            vl = float(np.mean(((pv - yva) ** 2)[mva.astype(bool)]))
            if vl < best - 1e-5:
                best, bad = vl, 0
                best_state = {k: v.clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
                if bad >= cfg["patience"]:
                    break
    if best_state:
        model.load_state_dict(best_state)
    return model


def train_graph(spatial, temporal, Xtr, ytr, mtr, ops, horizon, cfg,
                epochs, window, device, batch: int = 16):
    """Mini-batched over windows.

    Full-batch was fine at ~50 windows and stops being fine as collection
    grows: activations scale with (windows x nodes x channels), so a few
    hundred windows over 7k nodes runs to gigabytes. Batching keeps memory
    flat as the dataset grows.
    """
    a_fwd, a_bwd, edges = ops
    model = GraphForecaster(Xtr.shape[3], horizon, hidden=32, spatial=spatial,
                            temporal=temporal, layers=2, dropout=cfg["dropout"],
                            window=window).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=cfg["lr"])
    n = len(Xtr)
    rng = np.random.default_rng(cfg["seed"])

    for _ in range(epochs):
        model.train()
        for lo in range(0, n, batch):
            idx = slice(lo, min(lo + batch, n))
            X = torch.from_numpy(Xtr[idx]).to(device)
            y = torch.from_numpy(ytr[idx]).to(device)
            m = torch.from_numpy(mtr[idx]).to(device).float()
            opt.zero_grad()
            pred = model(X, a_fwd, a_bwd, edges).permute(0, 2, 1)
            loss = (((pred - y) ** 2) * m).sum() / m.sum().clamp(min=1.0)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
    return model


def predict_graph(model, X, ops, horizon, device, batch: int = 16) -> np.ndarray:
    """Batched inference, for the same memory reason as training."""
    a_fwd, a_bwd, edges = ops
    model.eval()
    out = []
    with torch.no_grad():
        for lo in range(0, len(X), batch):
            xb = torch.from_numpy(X[lo:lo + batch]).to(device)
            p = model(xb, a_fwd, a_bwd, edges)      # (b, N, H)
            out.append(p.cpu().numpy())
    return np.concatenate(out).reshape(-1, horizon)


def main() -> None:
    cfg = CONFIG["training"]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="core")
    ap.add_argument("--epochs-seq", type=int, default=8)
    ap.add_argument("--epochs-graph", type=int, default=60)
    ap.add_argument("--move-threshold", type=float, default=2.0)
    ap.add_argument("--only", help="comma-separated subset of model names")
    args = ap.parse_args()

    torch.manual_seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"

    path = data_path("processed", f"graph_dataset_{args.tier}.npz")
    if not path.exists():
        raise SystemExit(f"{path} missing. Run `python -m src.features.graph_dataset`.")
    d = np.load(path, allow_pickle=True)
    values, observed, tfeat = d["values"], d["observed"], d["tfeat"]
    mu, sd, edge_index = d["mu"], d["sd"], d["edge_index"]
    window, horizon = int(d["window"]), int(d["horizon"])
    N = values.shape[1]

    idx_tr, idx_va, idx_te = d["idx_train"], d["idx_val"], d["idx_test"]
    if len(idx_te) == 0:
        idx_te = idx_tr
        print("WARNING: no test windows — scoring in-sample.\n")

    # Per-segment view (classical + sequence) and whole-city view (graph).
    Xtr, ytr, mtr, _ = node_samples(values, observed, tfeat, idx_tr, window, horizon)
    Xva, yva, mva, _ = node_samples(values, observed, tfeat, idx_va, window, horizon)
    Xte, yte, mte, segte = node_samples(values, observed, tfeat, idx_te, window, horizon)
    GXtr, Gytr, Gmtr = graph_samples(values, observed, tfeat, idx_tr, window, horizon)
    GXte, _, _ = graph_samples(values, observed, tfeat, idx_te, window, horizon)

    print(f"device {device} | nodes {N:,} | windows train {len(idx_tr)} "
          f"val {len(idx_va)} test {len(idx_te)}")
    print(f"evaluation rows: {len(Xte):,} | observed targets "
          f"{int(mte.sum()):,}\n")

    wanted = set(args.only.split(",")) if args.only else None
    def run(name): return wanted is None or name in wanted

    results: dict[str, dict] = {}
    preds: dict[str, np.ndarray] = {}

    def record(name, pred, secs):
        preds[name] = pred
        results[name] = metrics(pred, yte, mte, segte, mu, sd)
        results[name]["secs"] = secs
        print(f"  {name:<14} MAE {results[name]['mae']:>5.2f}  ({secs:.0f}s)")

    print("baselines")
    if run("persistence"):
        record("persistence", baseline_persistence(Xte, horizon), 0)
    if run("historical"):
        record("historical", np.zeros((len(Xte), horizon), dtype=np.float32), 0)

    print("classical")
    ok = fully_observed(mtr)
    fXtr, fytr = flatten_windows(Xtr)[ok], ytr[ok]
    fXte = flatten_windows(Xte)
    for name in CLASSICAL:
        if not run(name):
            continue
        t0 = time.time()
        p = fit_predict(name, fXtr, fytr, fXte, seed=cfg["seed"])
        if p is not None:
            record(name, p, time.time() - t0)

    print("sequence")
    for name, cell in SEQ_MODELS.items():
        if not run(name):
            continue
        t0 = time.time()
        model = train_sequence(cell, Xtr, ytr, mtr, Xva, yva, mva, horizon,
                               cfg, args.epochs_seq, device)
        model.eval()
        with torch.no_grad():
            p = model(torch.from_numpy(Xte).to(device)).cpu().numpy()
        record(name, p, time.time() - t0)

    print("graph")
    for name, (spatial, temporal) in GRAPH_MODELS.items():
        if not run(name):
            continue
        t0 = time.time()
        ops = build_operators(edge_index, N, spatial, device)
        model = train_graph(spatial, temporal, GXtr, Gytr, Gmtr, ops, horizon,
                            cfg, args.epochs_graph, window, device)
        # (S, N, H) -> (S*N, H), matching node_samples ordering.
        record(name, predict_graph(model, GXte, ops, horizon, device),
               time.time() - t0)

    # Movers: where traffic actually changed over the horizon.
    last = Xte[:, -1, 0:1]
    last_kmh = last * sd[segte][:, None] + mu[segte][:, None]
    true_kmh = yte * sd[segte][:, None] + mu[segte][:, None]
    movers = mte.astype(bool) & (np.abs(true_kmh - last_kmh) > args.move_threshold)
    share = movers.sum() / max(1, mte.astype(bool).sum())

    order = sorted(results, key=lambda k: metrics(
        preds[k], yte, movers, segte, mu, sd)["mae"])
    print(f"\n{'='*62}\nRANKED by MAE on segments changing >{args.move_threshold:g} km/h "
          f"({share:.0%} of targets)\n")
    print(f"{'model':<16}{'MAE move':>10}{'RMSE':>8}{'MAE all':>9}{'MAPE%':>8}{'train':>8}")
    for name in order:
        mv = metrics(preds[name], yte, movers, segte, mu, sd)
        al = results[name]
        print(f"{name:<16}{mv['mae']:>10.2f}{mv['rmse']:>8.2f}"
              f"{al['mae']:>9.2f}{mv['mape']:>8.1f}{al['secs']:>7.0f}s")

    best = order[0]
    print(f"\nbest: {best}")
    if best in CLASSICAL:
        print("A classical model leading is expected at this dataset size: deep\n"
              "models need many distinct timestamps, and there are few so far.")


if __name__ == "__main__":
    main()
