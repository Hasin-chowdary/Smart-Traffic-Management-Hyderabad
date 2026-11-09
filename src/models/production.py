"""Train the chosen model for deployment and save it.

Selection happens in benchmark.py, on the held-out test days. This retrains the
winner on train + validation and saves the weights the router and dashboard
load. The test split is deliberately NOT included: it is the only honest
estimate of how the deployed model behaves, and folding it in would leave no
way to check the production model at all.

Run:  python -m src.models.production --model stgcn
"""
from __future__ import annotations

import argparse
import time

import numpy as np
import torch

from src.config import CONFIG, data_path
from src.models.benchmark import (graph_samples, node_samples, predict_graph,
                                  train_graph, train_sequence)
from src.models.predict import ARCHITECTURES, load_dataset
from src.models.train import metrics


def main() -> None:
    cfg = CONFIG["training"]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", required=True, choices=list(ARCHITECTURES))
    ap.add_argument("--tier", default="core")
    ap.add_argument("--epochs", type=int, default=None)
    args = ap.parse_args()

    torch.manual_seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    device = "cuda" if torch.cuda.is_available() else "cpu"

    d = load_dataset(args.tier)
    values, observed, tfeat = d["values"], d["observed"], d["tfeat"]
    mu, sd, edge_index = d["mu"], d["sd"], d["edge_index"]
    window, horizon = int(d["window"]), int(d["horizon"])
    N = values.shape[1]

    # Train on everything except the held-out test days.
    fit_idx = np.concatenate([d["idx_train"], d["idx_val"]])
    fit_idx.sort()
    test_idx = d["idx_test"]
    print(f"{args.model}: fitting on {len(fit_idx)} windows, "
          f"holding out {len(test_idx)} for the honest score")

    family, kwargs = ARCHITECTURES[args.model]
    t0 = time.time()

    if family == "sequence":
        epochs = args.epochs or 6
        Xf, yf, mf, _ = node_samples(values, observed, tfeat, fit_idx, window, horizon)
        Xt, yt, mt, segt = node_samples(values, observed, tfeat, test_idx,
                                        window, horizon)
        model = train_sequence(kwargs["cell"], Xf, yf, mf,
                               np.empty((0, window, Xf.shape[2]), np.float32),
                               np.empty((0, horizon), np.float32),
                               np.empty((0, horizon), bool),
                               horizon, cfg, epochs, device)
        model.eval()
        with torch.no_grad():
            pred = model(torch.from_numpy(Xt).to(device)).cpu().numpy()
    else:
        epochs = args.epochs or 100
        GXf, Gyf, Gmf = graph_samples(values, observed, tfeat, fit_idx, window, horizon)
        GXt, _, _ = graph_samples(values, observed, tfeat, test_idx, window, horizon)
        # Xt is needed for the movers metric, which graph models were skipping.
        Xt, yt, mt, segt = node_samples(values, observed, tfeat, test_idx,
                                        window, horizon)
        from src.models.graph_models import build_operators
        ops = build_operators(edge_index, N, kwargs["spatial"], device)
        model = train_graph(kwargs["spatial"], kwargs["temporal"], GXf, Gyf, Gmf,
                            ops, horizon, cfg, epochs, window, device)
        pred = predict_graph(model, GXt, ops, horizon, device)

    took = time.time() - t0

    # Score on the untouched test days, overall and on movers.
    all_m = metrics(pred, yt, mt, segt, mu, sd)
    print(f"\ntrained in {took:.0f}s")
    print(f"test MAE (all)    {all_m['mae']:.2f} km/h")

    last_kmh = Xt[:, -1, 0:1] * sd[segt][:, None] + mu[segt][:, None]
    true_kmh = yt * sd[segt][:, None] + mu[segt][:, None]
    movers = mt.astype(bool) & (np.abs(true_kmh - last_kmh) > 2.0)
    mv = metrics(pred, yt, movers, segt, mu, sd)
    print(f"test MAE (moving) {mv['mae']:.2f} km/h over {movers.sum():,} targets")

    out = data_path("processed", f"production_{args.model}_{args.tier}.pt")
    torch.save({"state_dict": model.state_dict(), "model": args.model,
                "tier": args.tier, "horizon": horizon, "window": window,
                "n_nodes": N, "test_mae": all_m["mae"]}, out)
    print(f"\nWrote {out}")
    print("Now run: python -m src.models.predict --model " + args.model)


if __name__ == "__main__":
    main()
