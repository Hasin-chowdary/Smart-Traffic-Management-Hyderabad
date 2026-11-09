"""Spatio-temporal GNN for road-speed forecasting.

Diffusion convolution is implemented directly on a sparse adjacency rather than
via torch-geometric: the operation is a dozen lines, and it keeps the project
off a dependency whose wheels are tied to specific torch/CUDA builds.

Design, given this dataset: temporal encoding first (a GRU over the window),
then spatial diffusion over the road graph. Papers like STGCN interleave
temporal convolutions between graph layers, but with a 6-step window and few
hundred training samples that mostly adds parameters there is no data to fit.

Diffusion runs **both ways** along the graph. Roads are directed, and congestion
propagates backwards from a jam far more strongly than it propagates forwards,
so a forward-only operator would miss the dominant effect.
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn


def normalized_adjacency(edge_index: np.ndarray, num_nodes: int,
                         reverse: bool = False) -> torch.Tensor:
    """Random-walk normalised sparse adjacency D^-1 A, with self-loops.

    Self-loops keep isolated nodes (10%+ of this graph, where neighbours lack
    tile coverage) from becoming division-by-zero rows and vanishing.
    """
    src, dst = (edge_index[1], edge_index[0]) if reverse else (edge_index[0], edge_index[1])
    loops = np.arange(num_nodes)
    src = np.concatenate([src, loops])
    dst = np.concatenate([dst, loops])

    deg = np.bincount(src, minlength=num_nodes).astype(np.float32)
    deg[deg == 0] = 1.0
    vals = (1.0 / deg[src]).astype(np.float32)

    idx = torch.from_numpy(np.stack([dst, src]).astype(np.int64))
    # Indices are constructed here, not user-supplied, so skip the per-call
    # invariant check (and the warning it emits otherwise).
    return torch.sparse_coo_tensor(idx, torch.from_numpy(vals),
                                   (num_nodes, num_nodes),
                                   check_invariants=False).coalesce()


def _spmm(adj: torch.Tensor, x: torch.Tensor) -> torch.Tensor:
    """Apply an (N, N) sparse operator across the node axis of (B, N, C)."""
    B, N, C = x.shape
    h = x.permute(1, 0, 2).reshape(N, B * C)
    h = torch.sparse.mm(adj, h)
    return h.reshape(N, B, C).permute(1, 0, 2)


class DiffusionConv(nn.Module):
    """H' = sum_k (A_fwd^k H W_k + A_bwd^k H V_k)."""

    def __init__(self, in_dim: int, out_dim: int, k_hops: int = 2) -> None:
        super().__init__()
        self.k = k_hops
        # k+1 supports per direction (k=0 is the identity term), two directions.
        self.lin = nn.Linear(in_dim * (2 * k_hops + 1), out_dim)

    def forward(self, x: torch.Tensor, a_fwd: torch.Tensor,
                a_bwd: torch.Tensor) -> torch.Tensor:
        supports = [x]
        h = x
        for _ in range(self.k):
            h = _spmm(a_fwd, h)
            supports.append(h)
        h = x
        for _ in range(self.k):
            h = _spmm(a_bwd, h)
            supports.append(h)
        return self.lin(torch.cat(supports, dim=-1))


class STGNN(nn.Module):
    def __init__(self, n_features: int, horizon: int, hidden: int = 64,
                 gnn_layers: int = 2, k_hops: int = 2, dropout: float = 0.2) -> None:
        super().__init__()
        self.encoder = nn.GRU(n_features, hidden, batch_first=True)
        self.convs = nn.ModuleList(
            [DiffusionConv(hidden, hidden, k_hops) for _ in range(gnn_layers)])
        self.norms = nn.ModuleList([nn.LayerNorm(hidden) for _ in range(gnn_layers)])
        self.drop = nn.Dropout(dropout)
        self.head = nn.Linear(hidden, horizon)

    def forward(self, x: torch.Tensor, a_fwd: torch.Tensor,
                a_bwd: torch.Tensor) -> torch.Tensor:
        # x: (B, W, N, F) -> (B, N, horizon)
        B, W, N, F = x.shape
        h = x.permute(0, 2, 1, 3).reshape(B * N, W, F)
        _, hn = self.encoder(h)
        h = hn[-1].reshape(B, N, -1)

        for conv, norm in zip(self.convs, self.norms):
            h = norm(h + self.drop(torch.relu(conv(h, a_fwd, a_bwd))))
        return self.head(h)
