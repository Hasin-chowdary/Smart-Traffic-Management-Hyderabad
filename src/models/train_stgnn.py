"""Train the ST-GNN and compare it against the same baselines as the LSTM.

Scored identically to src/models/train.py so the numbers are directly
comparable -- including the 'segments actually changing' table, which is where
a spatial model should earn its keep: congestion arriving from an upstream road
is precisely the signal a per-segment LSTM cannot see.

Run:  python -m src.models.train_stgnn
"""
from __future__ import annotations

import argparse

import numpy as np
import torch

from src.config import CONFIG, data_path
from src.models.stgnn import STGNN, normalized_adjacency
from src.models.train import metrics


def windows(values: np.ndarray, tfeat: np.ndarray, starts: np.ndarray,
            window: int, horizon: int) -> tuple[torch.Tensor, ...]:
    """Slice (B, W, N, F) inputs and (B, horizon, N) targets on the fly."""
    T, N = values.shape
    xs, ys = [], []
    for s in starts:
        v = values[s:s + window][:, :, None]                     # (W, N, 1)
        tf = np.repeat(tfeat[s:s + window][:, None, :], N, axis=1)  # (W, N, Ft)
        xs.append(np.concatenate([v, tf], axis=2))
        ys.append(values[s + window:s + window + horizon])       # (H, N)
    return (torch.from_numpy(np.stack(xs).astype(np.float32)),
            torch.from_numpy(np.stack(ys).astype(np.float32)))


def target_mask(observed: np.ndarray, starts: np.ndarray,
                window: int, horizon: int) -> torch.Tensor:
    return torch.from_numpy(np.stack(
        [observed[s + window:s + window + horizon] for s in starts]))


def flatten(pred: np.ndarray, true: np.ndarray, mask: np.ndarray, n_nodes: int):
    """(B, H, N) -> (B*N, H) so the shared metric helpers apply unchanged."""
    p = pred.transpose(0, 2, 1).reshape(-1, pred.shape[1])
    t = true.transpose(0, 2, 1).reshape(-1, true.shape[1])
    m = mask.transpose(0, 2, 1).reshape(-1, mask.shape[1])
    seg = np.tile(np.arange(n_nodes), pred.shape[0])
    return p, t, m, seg


def main() -> None:
    cfg = CONFIG["training"]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="core")
    ap.add_argument("--epochs", type=int, default=cfg["epochs"])
    ap.add_argument("--lr", type=float, default=cfg["lr"])
    ap.add_argument("--hidden", type=int, default=cfg["hidden_size"])
    ap.add_argument("--k-hops", type=int, default=2)
    ap.add_argument("--gnn-layers", type=int, default=2)
    ap.add_argument("--move-threshold", type=float, default=2.0)
    args = ap.parse_args()

    torch.manual_seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"

    path = data_path("processed", f"graph_dataset_{args.tier}.npz")
    if not path.exists():
        raise SystemExit(f"{path} not found. Run `python -m src.features.graph_dataset` first.")
    d = np.load(path, allow_pickle=True)

    values, observed, tfeat = d["values"], d["observed"], d["tfeat"]
    mu, sd, edge_index = d["mu"], d["sd"], d["edge_index"]
    window, horizon = int(d["window"]), int(d["horizon"])
    bin_min = int(d["bin_minutes"])
    T, N = values.shape

    a_fwd = normalized_adjacency(edge_index, N, reverse=False).to(device)
    a_bwd = normalized_adjacency(edge_index, N, reverse=True).to(device)

    n_feat = 1 + tfeat.shape[1]
    print(f"device: {device}")
    print(f"nodes {N:,}  edges {edge_index.shape[1]:,}  bins {T}")
    print(f"window {window} ({window*bin_min} min) -> horizon {horizon} "
          f"({horizon*bin_min} min)")
    for k in ("train", "val", "test"):
        print(f"  {k:<5}: {len(d['idx_' + k]):>5} samples")

    idx_tr = d["idx_train"]
    if len(idx_tr) == 0:
        raise SystemExit("No training windows yet — collect more data.")

    Xtr, ytr = windows(values, tfeat, idx_tr, window, horizon)
    mtr = target_mask(observed, idx_tr, window, horizon)

    model = STGNN(n_feat, horizon, args.hidden, args.gnn_layers,
                  args.k_hops, cfg["dropout"]).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    print(f"\nST-GNN {sum(p.numel() for p in model.parameters()):,} params")

    Xtr, ytr, mtr = Xtr.to(device), ytr.to(device), mtr.to(device)
    for epoch in range(1, args.epochs + 1):
        model.train()
        opt.zero_grad()
        pred = model(Xtr, a_fwd, a_bwd).permute(0, 2, 1)      # (B, H, N)
        m = mtr.float()
        denom = m.sum().clamp(min=1.0)
        loss = (((pred - torch.nan_to_num(ytr)) ** 2) * m).sum() / denom
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        opt.step()
        if epoch % 5 == 0 or epoch == 1:
            print(f"epoch {epoch:>3}  train {loss.item():.4f}")

    have = {k: len(d["idx_" + k]) > 0 for k in ("val", "test")}
    score_on = "test" if have["test"] else ("val" if have["val"] else "train")
    idx = d[f"idx_{score_on}"]
    Xs, ys = windows(values, tfeat, idx, window, horizon)
    ms = target_mask(observed, idx, window, horizon)

    model.eval()
    with torch.no_grad():
        pred = model(Xs.to(device), a_fwd, a_bwd).permute(0, 2, 1).cpu().numpy()

    p, t, m, seg = flatten(pred, ys.numpy(), ms.numpy(), N)
    # Persistence: last observed step, repeated. Historical average is 0 in
    # scaled space by construction.
    last = Xs.numpy()[:, -1, :, 0]                                # (B, N)
    pers = np.repeat(last.reshape(-1, 1), horizon, axis=1)
    hist = np.zeros_like(pers)

    print(f"\n--- scored on {score_on} "
          f"({'HELD OUT' if score_on != 'train' else 'IN-SAMPLE, not a real score'}) ---")
    print(f"{'model':<16}{'MAE km/h':>10}{'RMSE':>9}{'MAPE %':>9}")
    rows = [("ST-GNN", p), ("persistence", pers), ("historical avg", hist)]
    for name, arr in rows:
        mt = metrics(arr, t, m, seg, mu, sd)
        print(f"{name:<16}{mt['mae']:>10.2f}{mt['rmse']:>9.2f}{mt['mape']:>9.1f}")

    last_kmh = last.reshape(-1, 1) * sd[seg][:, None] + mu[seg][:, None]
    true_kmh = t * sd[seg][:, None] + mu[seg][:, None]
    movers = m.astype(bool) & (np.abs(true_kmh - last_kmh) > args.move_threshold)
    share = movers.sum() / max(1, m.astype(bool).sum())
    print(f"\n--- only segments changing >{args.move_threshold:g} km/h "
          f"({share:.0%} of observed targets) ---")
    print(f"{'model':<16}{'MAE km/h':>10}{'RMSE':>9}{'MAPE %':>9}")
    for name, arr in rows:
        mt = metrics(arr, t, movers, seg, mu, sd)
        print(f"{name:<16}{mt['mae']:>10.2f}{mt['rmse']:>9.2f}{mt['mape']:>9.1f}")

    if score_on == "train":
        print(f"\nWARNING: {len(idx_tr)} training samples and no held-out split. "
              f"This run proves the model executes; it says nothing about accuracy.")

    out = data_path("processed", f"model_stgnn_{args.tier}.pt")
    torch.save({"state_dict": model.state_dict(), "n_features": n_feat,
                "horizon": horizon, "window": window, "n_nodes": N}, out)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
