"""Train the LSTM baseline and score it against non-learned baselines.

A forecast model is only interesting relative to the trivial alternatives, so
this always reports two of them:

  persistence         predict the last observed speed, unchanged
  historical average  predict that segment's own mean speed

Traffic is strongly autocorrelated over an hour, so persistence is a genuinely
strong baseline. If the LSTM cannot beat it, the LSTM is not doing anything.

Run:  python -m src.models.train
      python -m src.models.train --cell gru --epochs 50
"""
from __future__ import annotations

import argparse

import numpy as np
import torch
from torch.utils.data import DataLoader, TensorDataset

from src.config import CONFIG, data_path
from src.models.lstm import SpeedForecaster, masked_mse


def load_split(d: dict, name: str) -> tuple[torch.Tensor, ...]:
    return (torch.from_numpy(d[f"X_{name}"]),
            torch.from_numpy(d[f"y_{name}"]),
            torch.from_numpy(d[f"ymask_{name}"]),
            torch.from_numpy(d[f"seg_{name}"].astype(np.int64)))


def to_kmh(scaled: np.ndarray, seg: np.ndarray, mu: np.ndarray,
           sd: np.ndarray) -> np.ndarray:
    """Undo the per-segment z-score so errors are reported in km/h."""
    return scaled * sd[seg][:, None] + mu[seg][:, None]


def metrics(pred_s: np.ndarray, true_s: np.ndarray, mask: np.ndarray,
            seg: np.ndarray, mu: np.ndarray, sd: np.ndarray) -> dict:
    p, t = to_kmh(pred_s, seg, mu, sd), to_kmh(true_s, seg, mu, sd)
    m = mask.astype(bool)
    if not m.any():
        return {"mae": float("nan"), "rmse": float("nan"), "mape": float("nan"), "n": 0}
    err = p[m] - t[m]
    denom = np.clip(np.abs(t[m]), 1.0, None)   # roads can read 0 km/h
    return {"mae": float(np.abs(err).mean()),
            "rmse": float(np.sqrt((err ** 2).mean())),
            "mape": float((np.abs(err) / denom).mean() * 100),
            "n": int(m.sum())}


def baseline_persistence(X: np.ndarray, horizon: int) -> np.ndarray:
    """Repeat the last observed (scaled) speed across the horizon."""
    return np.repeat(X[:, -1, 0:1], horizon, axis=1)


def baseline_historical(X: np.ndarray, horizon: int) -> np.ndarray:
    """Per-segment mean is 0 after z-scoring, so this predicts the mean."""
    return np.zeros((X.shape[0], horizon), dtype=np.float32)


def evaluate(model: torch.nn.Module, loader: DataLoader, device: str) -> np.ndarray:
    model.eval()
    preds = []
    with torch.no_grad():
        for xb, _, _, _ in loader:
            preds.append(model(xb.to(device)).cpu().numpy())
    return np.concatenate(preds) if preds else np.empty((0, 0), dtype=np.float32)


def main() -> None:
    cfg = CONFIG["training"]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="core")
    ap.add_argument("--cell", default="lstm", choices=["lstm", "gru"])
    ap.add_argument("--epochs", type=int, default=cfg["epochs"])
    ap.add_argument("--batch-size", type=int, default=cfg["batch_size"])
    ap.add_argument("--lr", type=float, default=cfg["lr"])
    ap.add_argument("--move-threshold", type=float, default=2.0,
                    help="km/h of real change that counts as 'traffic moved'")
    args = ap.parse_args()

    torch.manual_seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"

    path = data_path("processed", f"dataset_{args.tier}.npz")
    if not path.exists():
        raise SystemExit(f"{path} not found. Run `python -m src.features.dataset` first.")
    d = np.load(path, allow_pickle=True)
    mu, sd = d["mu"], d["sd"]
    horizon, window = int(d["horizon"]), int(d["window"])
    bin_min = int(d["bin_minutes"])

    Xtr, ytr, mtr, str_ = load_split(d, "train")
    n_feat = Xtr.shape[2]
    print(f"device: {device}")
    print(f"train {len(Xtr):,} | val {len(d['X_val']):,} | test {len(d['X_test']):,}")
    print(f"window {window} bins ({window*bin_min} min) -> horizon {horizon} bins "
          f"({horizon*bin_min} min)\n")

    have_val = len(d["X_val"]) > 0
    have_test = len(d["X_test"]) > 0

    train_loader = DataLoader(TensorDataset(Xtr, ytr, mtr, str_),
                              batch_size=args.batch_size, shuffle=True)

    model = SpeedForecaster(n_feat, horizon, cfg["hidden_size"],
                            cfg["num_layers"], cfg["dropout"], args.cell).to(device)
    opt = torch.optim.Adam(model.parameters(), lr=args.lr)
    print(f"{args.cell.upper()} {sum(p.numel() for p in model.parameters()):,} params")

    # Early stopping needs a held-out split; without one, just run the epochs
    # and be explicit that the reported numbers are in-sample.
    eval_name = "val" if have_val else None
    best, bad, best_state = float("inf"), 0, None

    for epoch in range(1, args.epochs + 1):
        model.train()
        total, nb = 0.0, 0
        for xb, yb, mb, _ in train_loader:
            xb, yb, mb = xb.to(device), yb.to(device), mb.to(device)
            opt.zero_grad()
            loss = masked_mse(model(xb), yb, mb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
            opt.step()
            total += loss.item()
            nb += 1
        train_loss = total / max(nb, 1)

        line = f"epoch {epoch:>3}  train {train_loss:.4f}"
        if eval_name:
            Xv, yv, mv, sv = load_split(d, "val")
            vl = DataLoader(TensorDataset(Xv, yv, mv, sv), batch_size=args.batch_size)
            pv = evaluate(model, vl, device)
            vloss = float(np.mean(((pv - yv.numpy()) ** 2)[mv.numpy().astype(bool)]))
            line += f"  val {vloss:.4f}"
            if vloss < best - 1e-5:
                best, bad = vloss, 0
                best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            else:
                bad += 1
                if bad >= cfg["patience"]:
                    print(line + "  (early stop)")
                    break
        print(line)

    if best_state is not None:
        model.load_state_dict(best_state)

    # Score on the most held-out split available, and say which one it was.
    score_on = "test" if have_test else ("val" if have_val else "train")
    Xs, ys, ms, ss = load_split(d, score_on)
    loader = DataLoader(TensorDataset(Xs, ys, ms, ss), batch_size=args.batch_size)
    pred = evaluate(model, loader, device)

    Xn, yn, mn, sn = Xs.numpy(), ys.numpy(), ms.numpy(), ss.numpy()
    rows = [
        (args.cell.upper(), metrics(pred, yn, mn, sn, mu, sd)),
        ("persistence", metrics(baseline_persistence(Xn, horizon), yn, mn, sn, mu, sd)),
        ("historical avg", metrics(baseline_historical(Xn, horizon), yn, mn, sn, mu, sd)),
    ]

    print(f"\n--- scored on {score_on} split "
          f"({'HELD OUT' if score_on != 'train' else 'IN-SAMPLE, not a real score'}) ---")
    print(f"{'model':<16}{'MAE km/h':>10}{'RMSE':>9}{'MAPE %':>9}")
    for name, mt in rows:
        print(f"{name:<16}{mt['mae']:>10.2f}{mt['rmse']:>9.2f}{mt['mape']:>9.1f}")

    # Most segment-hours barely move, so an all-samples average mostly measures
    # how well a model reproduces "nothing happened". The useful question is
    # what it does when traffic is actually changing.
    last_kmh = to_kmh(Xn[:, -1, 0:1], sn, mu, sd)
    change = np.abs(to_kmh(yn, sn, mu, sd) - last_kmh)
    movers = mn.astype(bool) & (change > args.move_threshold)
    share = movers.sum() / max(1, mn.astype(bool).sum())
    print(f"\n--- only segments changing >{args.move_threshold:g} km/h "
          f"({share:.0%} of observed targets) ---")
    print(f"{'model':<16}{'MAE km/h':>10}{'RMSE':>9}{'MAPE %':>9}")
    for name, pred_arr in (("persistence", baseline_persistence(Xn, horizon)),
                           ("historical avg", baseline_historical(Xn, horizon)),
                           (args.cell.upper(), pred)):
        mt = metrics(pred_arr, yn, movers, sn, mu, sd)
        print(f"{name:<16}{mt['mae']:>10.2f}{mt['rmse']:>9.2f}{mt['mape']:>9.1f}")

    lstm_mae, pers_mae = rows[0][1]["mae"], rows[1][1]["mae"]
    if np.isfinite(lstm_mae) and np.isfinite(pers_mae):
        gain = (pers_mae - lstm_mae) / pers_mae * 100
        verdict = "beats" if gain > 0 else "LOSES to"
        print(f"\n{args.cell.upper()} {verdict} persistence by {abs(gain):.1f}% MAE")

    if score_on == "train":
        print("\nWARNING: no held-out data yet, so these numbers are in-sample and "
              "will look better than reality. Re-run once collection gives you "
              "~60+ bins.")

    out = data_path("processed", f"model_{args.cell}_{args.tier}.pt")
    torch.save({"state_dict": model.state_dict(), "n_features": n_feat,
                "horizon": horizon, "window": window, "cell": args.cell,
                "config": dict(cfg)}, out)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
