"""LSTM/GRU baseline for per-segment speed forecasting.

Weights are shared across all segments: the model sees one road's recent speed
plus time-of-day/day-of-week features and predicts that road's next `horizon`
steps. It has no idea the roads are connected -- that is deliberate. This is
the number the ST-GNN has to beat to justify the graph.
"""
from __future__ import annotations

import torch
import torch.nn as nn


class SpeedForecaster(nn.Module):
    def __init__(self, n_features: int, horizon: int, hidden_size: int = 64,
                 num_layers: int = 2, dropout: float = 0.2, cell: str = "lstm") -> None:
        super().__init__()
        rnn = {"lstm": nn.LSTM, "gru": nn.GRU}[cell.lower()]
        self.rnn = rnn(
            input_size=n_features,
            hidden_size=hidden_size,
            num_layers=num_layers,
            batch_first=True,
            dropout=dropout if num_layers > 1 else 0.0,
        )
        self.head = nn.Sequential(
            nn.Dropout(dropout),
            nn.Linear(hidden_size, horizon),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # x: (batch, window, n_features) -> (batch, horizon)
        out, _ = self.rnn(x)
        return self.head(out[:, -1])


def masked_mse(pred: torch.Tensor, target: torch.Tensor,
               mask: torch.Tensor) -> torch.Tensor:
    """MSE over observed targets only.

    Interpolated cells are legitimate model input but scoring them would just
    reward reproducing the interpolation.
    """
    m = mask.float()
    denom = m.sum()
    if denom == 0:
        return pred.sum() * 0.0
    # Unobserved targets are NaN, and NaN * 0 is NaN -- zeroing them by mask
    # alone still poisons the sum. Neutralise them before weighting.
    safe = torch.nan_to_num(target, nan=0.0)
    return (((pred - safe) ** 2) * m).sum() / denom
