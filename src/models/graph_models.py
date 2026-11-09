"""Graph model family, behind one interface so the comparison is fair.

Spatial operators
  gcn        symmetric-normalised graph convolution (Kipf & Welling)
  gat        single/multi-head attention over incoming edges
  diffusion  bidirectional random-walk diffusion (see stgnn.py)

Temporal operators
  gru        recurrent encoder over the input window
  tcn        gated temporal convolutions -- the STGCN sandwich
  none       no temporal modelling at all; the last observed step only

`temporal="none"` exists to answer a specific question: how much does the road
graph buy on its own? A pure GCN or GAT sees one snapshot and no history, so it
is an ablation, not a competitor to the sequence models. Reporting it as a peer
of the LSTM would be misleading.
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn as nn

from src.models.stgnn import DiffusionConv, _spmm, normalized_adjacency


def symmetric_adjacency(edge_index: np.ndarray, num_nodes: int) -> torch.Tensor:
    """D^-1/2 (A + I) D^-1/2, undirected — the standard GCN operator."""
    src, dst = edge_index[0], edge_index[1]
    loops = np.arange(num_nodes)
    # Symmetrise: GCN assumes an undirected graph.
    s = np.concatenate([src, dst, loops])
    t = np.concatenate([dst, src, loops])

    deg = np.bincount(s, minlength=num_nodes).astype(np.float32)
    deg[deg == 0] = 1.0
    vals = (deg[s] ** -0.5) * (deg[t] ** -0.5)

    idx = torch.from_numpy(np.stack([t, s]).astype(np.int64))
    return torch.sparse_coo_tensor(idx, torch.from_numpy(vals.astype(np.float32)),
                                   (num_nodes, num_nodes),
                                   check_invariants=False).coalesce()


class GCNConv(nn.Module):
    def __init__(self, in_dim: int, out_dim: int) -> None:
        super().__init__()
        self.lin = nn.Linear(in_dim, out_dim)

    def forward(self, x: torch.Tensor, adj: torch.Tensor, *_) -> torch.Tensor:
        return self.lin(_spmm(adj, x))


class GATConv(nn.Module):
    """Attention over incoming edges, computed sparsely.

    Self-loops are added so a node can always attend to itself; without them
    the 10% of isolated nodes would produce empty softmax denominators.
    """

    def __init__(self, in_dim: int, out_dim: int, heads: int = 2,
                 slope: float = 0.2) -> None:
        super().__init__()
        assert out_dim % heads == 0, "out_dim must divide by heads"
        self.h, self.dk = heads, out_dim // heads
        self.lin = nn.Linear(in_dim, out_dim, bias=False)
        self.a_src = nn.Parameter(torch.empty(heads, self.dk))
        self.a_dst = nn.Parameter(torch.empty(heads, self.dk))
        nn.init.xavier_uniform_(self.a_src)
        nn.init.xavier_uniform_(self.a_dst)
        self.act = nn.LeakyReLU(slope)

    def forward(self, x: torch.Tensor, _adj, edges: torch.Tensor) -> torch.Tensor:
        B, N, _ = x.shape
        src, dst = edges[0], edges[1]
        E = src.numel()

        h = self.lin(x).view(B, N, self.h, self.dk)          # (B, N, H, dk)
        s = (h * self.a_src).sum(-1)                          # (B, N, H)
        d = (h * self.a_dst).sum(-1)
        e = self.act(s[:, src] + d[:, dst])                   # (B, E, H)

        # Segment softmax over edges sharing a destination.
        m = torch.full((B, N, self.h), float("-inf"), device=x.device)
        m = m.scatter_reduce(1, dst.view(1, E, 1).expand(B, E, self.h),
                             e, reduce="amax", include_self=True)
        m = torch.nan_to_num(m, neginf=0.0)
        ex = torch.exp(e - m[:, dst])
        denom = torch.zeros((B, N, self.h), device=x.device).index_add(1, dst, ex)
        alpha = ex / (denom[:, dst] + 1e-16)

        # Each edge's message comes from its source and accumulates at its
        # destination.
        msg = h[:, src] * alpha.unsqueeze(-1)                 # (B, E, H, dk)
        out = torch.zeros((B, N, self.h, self.dk),
                          device=x.device).index_add(1, dst, msg)
        return out.reshape(B, N, self.h * self.dk)


class GatedTemporalConv(nn.Module):
    """STGCN's gated 1-D convolution along time: (P) * sigmoid(Q)."""

    def __init__(self, in_dim: int, out_dim: int, kernel: int = 3) -> None:
        super().__init__()
        self.k = kernel
        self.conv = nn.Conv1d(in_dim, out_dim * 2, kernel)
        self.out_dim = out_dim

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (B, N, T, C) -> (B, N, T-k+1, out_dim)
        B, N, T, C = x.shape
        h = x.reshape(B * N, T, C).transpose(1, 2)
        h = self.conv(h).transpose(1, 2)
        p, q = h.chunk(2, dim=-1)
        return (p * torch.sigmoid(q)).reshape(B, N, -1, self.out_dim)


def make_spatial(kind: str, dim: int, k_hops: int, heads: int) -> nn.Module:
    if kind == "gcn":
        return GCNConv(dim, dim)
    if kind == "gat":
        return GATConv(dim, dim, heads=heads)
    if kind == "diffusion":
        return DiffusionConv(dim, dim, k_hops)
    raise ValueError(f"unknown spatial op {kind!r}")


class GraphForecaster(nn.Module):
    def __init__(self, n_features: int, horizon: int, hidden: int = 64,
                 spatial: str = "gcn", temporal: str = "gru", layers: int = 2,
                 k_hops: int = 2, heads: int = 2, dropout: float = 0.2,
                 window: int = 6, kernel: int = 3) -> None:
        super().__init__()
        self.spatial_kind, self.temporal_kind = spatial, temporal
        self.proj = nn.Linear(n_features, hidden)

        if temporal == "gru":
            self.encoder = nn.GRU(n_features, hidden, batch_first=True)
        elif temporal == "tcn":
            self.t1 = GatedTemporalConv(hidden, hidden, kernel)
            self.t2 = GatedTemporalConv(hidden, hidden, kernel)
            # Time steps surviving two kernel-k convolutions.
            self.t_out = max(1, window - 2 * (kernel - 1))
        elif temporal != "none":
            raise ValueError(f"unknown temporal op {temporal!r}")

        self.convs = nn.ModuleList(
            [make_spatial(spatial, hidden, k_hops, heads) for _ in range(layers)])
        self.norms = nn.ModuleList([nn.LayerNorm(hidden) for _ in range(layers)])
        self.drop = nn.Dropout(dropout)
        head_in = hidden * (self.t_out if temporal == "tcn" else 1)
        self.head = nn.Linear(head_in, horizon)

    def _spatial(self, h, a_fwd, a_bwd, edges):
        for conv, norm in zip(self.convs, self.norms):
            if self.spatial_kind == "diffusion":
                z = conv(h, a_fwd, a_bwd)
            elif self.spatial_kind == "gat":
                z = conv(h, None, edges)
            else:
                z = conv(h, a_fwd)
            h = norm(h + self.drop(torch.relu(z)))
        return h

    def forward(self, x, a_fwd, a_bwd, edges) -> torch.Tensor:
        # x: (B, W, N, F) -> (B, N, horizon)
        B, W, N, F = x.shape
        if self.temporal_kind == "gru":
            h = x.permute(0, 2, 1, 3).reshape(B * N, W, F)
            _, hn = self.encoder(h)
            h = hn[-1].reshape(B, N, -1)
            h = self._spatial(h, a_fwd, a_bwd, edges)
        elif self.temporal_kind == "tcn":
            h = self.proj(x).permute(0, 2, 1, 3)          # (B, N, W, C)
            h = self.t1(h)
            # Spatial mixing between the two temporal convolutions, applied one
            # timestep at a time: folding time into the batch would allocate
            # (B*T, N, C), which is hundreds of MB at N=7k.
            steps = [self._spatial(h[:, :, t], a_fwd, a_bwd, edges)
                     for t in range(h.shape[2])]
            h = torch.stack(steps, dim=2)
            h = self.t2(h).reshape(B, N, -1)
        else:                                             # spatial only
            h = self.proj(x[:, -1])                       # last step, no history
            h = self._spatial(h, a_fwd, a_bwd, edges)
        return self.head(h)


def build_operators(edge_index: np.ndarray, n_nodes: int, spatial: str, device: str):
    """Sparse operators / edge list required by the chosen spatial op."""
    a_fwd = a_bwd = edges = None
    if spatial == "diffusion":
        a_fwd = normalized_adjacency(edge_index, n_nodes, False).to(device)
        a_bwd = normalized_adjacency(edge_index, n_nodes, True).to(device)
    elif spatial == "gcn":
        a_fwd = symmetric_adjacency(edge_index, n_nodes).to(device)
    elif spatial == "gat":
        loops = np.arange(n_nodes)
        e = np.stack([np.concatenate([edge_index[0], loops]),
                      np.concatenate([edge_index[1], loops])])
        edges = torch.from_numpy(e.astype(np.int64)).to(device)
    return a_fwd, a_bwd, edges
