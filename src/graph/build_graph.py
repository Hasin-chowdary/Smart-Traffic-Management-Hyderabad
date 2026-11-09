"""Build the ST-GNN graph over road segments.

Segments are the *nodes*. Two segments are connected when they meet at an
intersection and traffic can physically flow from one into the other — this is
the line graph of the road network, which is the representation ST-GNNs
(DCRNN, STGCN, Graph WaveNet) expect.

Run:  python -m src.graph.build_graph
Writes: data/graph/edge_index.npy, node_index.csv, adjacency_stats.txt
"""
from __future__ import annotations

import argparse
from collections import defaultdict

import numpy as np
import pandas as pd

from src.config import CONFIG, data_path


def load_segments() -> pd.DataFrame:
    path = data_path("network", "segments.parquet")
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run `python -m src.data.road_network` first."
        )
    return pd.read_parquet(
        path, columns=["seg_id", "from_node", "to_node", "oneway", "length_m", "highway"]
    )


def build_edge_index(segs: pd.DataFrame, respect_oneway: bool) -> np.ndarray:
    """Return a (2, E) COO edge index in PyG order: row 0 = source, row 1 = target."""
    idx = {sid: i for i, sid in enumerate(segs["seg_id"])}

    # For each intersection node, which segments start there and which end there.
    starts_at: dict[object, list[str]] = defaultdict(list)
    ends_at: dict[object, list[str]] = defaultdict(list)
    for r in segs.itertuples(index=False):
        if respect_oneway and r.oneway:
            ends_at[r.to_node].append(r.seg_id)
            starts_at[r.from_node].append(r.seg_id)
        else:
            # Two-way road: it both arrives at and departs from either endpoint.
            for n in (r.from_node, r.to_node):
                starts_at[n].append(r.seg_id)
                ends_at[n].append(r.seg_id)

    pairs: set[tuple[int, int]] = set()
    for node, incoming in ends_at.items():
        for a in incoming:
            for b in starts_at.get(node, ()):
                if a != b:
                    pairs.add((idx[a], idx[b]))

    if not pairs:
        return np.zeros((2, 0), dtype=np.int64)
    return np.array(sorted(pairs), dtype=np.int64).T


def covered_segments() -> set[str] | None:
    """Segments that conflation actually matched to live tile data."""
    path = data_path("network", "tile_to_segment.parquet")
    if not path.exists():
        return None
    return set(pd.read_parquet(path, columns=["seg_id"])["seg_id"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--covered-only", action="store_true",
                    help="keep only segments that conflation matched to tile data. "
                         "The coarse region tier covers highways only, so without "
                         "this most HMDA segments are permanently featureless.")
    args = ap.parse_args()

    segs = load_segments()
    if args.covered_only:
        covered = covered_segments()
        if covered is None:
            raise SystemExit("No tile_to_segment.parquet — run `python -m src.data.conflate` first.")
        before = len(segs)
        segs = segs[segs["seg_id"].isin(covered)].reset_index(drop=True)
        print(f"restricted to conflation-covered segments: {before:,} -> {len(segs):,}\n")

    respect = CONFIG["graph"]["respect_oneway"]
    edge_index = build_edge_index(segs, respect)

    n, e = len(segs), edge_index.shape[1]
    deg = np.bincount(edge_index[0], minlength=n) if e else np.zeros(n, dtype=int)
    isolated = int((deg == 0).sum())

    np.save(data_path("graph", "edge_index.npy"), edge_index)
    segs[["seg_id"]].reset_index().rename(columns={"index": "node_idx"}).to_csv(
        data_path("graph", "node_index.csv"), index=False
    )

    stats = (
        f"nodes (segments): {n}\n"
        f"directed edges:   {e}\n"
        f"mean out-degree:  {deg.mean():.2f}\n"
        f"max out-degree:   {int(deg.max()) if e else 0}\n"
        f"isolated nodes:   {isolated}\n"
        f"respect_oneway:   {respect}\n"
        f"density:          {e / (n * (n - 1)):.5f}\n"
    )
    data_path("graph", "adjacency_stats.txt").write_text(stats, encoding="utf-8")
    print(stats)
    print(f"Wrote {data_path('graph', 'edge_index.npy')}")


if __name__ == "__main__":
    main()
