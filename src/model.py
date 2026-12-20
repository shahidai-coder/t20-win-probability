"""The network and the small helpers the training script and the app share."""
from __future__ import annotations

import numpy as np
import torch
from torch import nn


class WinProbNet(nn.Module):
    """A plain MLP: scaled match state in, one logit out (the chasing team's chance of winning)."""

    def __init__(self, n_in: int, hidden: list[int], dropout: float = 0.0, activation: str = "relu"):
        super().__init__()
        act = {"relu": nn.ReLU, "gelu": nn.GELU, "silu": nn.SiLU}[activation]
        layers, d = [], n_in
        for h in hidden:
            layers += [nn.Linear(d, h), act(), nn.Dropout(dropout)]
            d = h
        layers.append(nn.Linear(d, 1))
        self.net = nn.Sequential(*layers)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x).squeeze(-1)


class Scaler:
    """Standardises inputs with statistics from the training seasons only."""

    def __init__(self, mean=None, std=None):
        self.mean, self.std = mean, std

    def fit(self, X: np.ndarray) -> "Scaler":
        self.mean = X.mean(0)
        self.std = X.std(0) + 1e-6
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return ((X - self.mean) / self.std).astype(np.float32)

    def to_dict(self) -> dict:
        return {"mean": [float(v) for v in self.mean], "std": [float(v) for v in self.std]}

    @classmethod
    def from_dict(cls, d: dict) -> "Scaler":
        return cls(np.array(d["mean"], dtype=np.float32), np.array(d["std"], dtype=np.float32))


def set_seed(seed: int):
    import random
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


@torch.no_grad()
def predict_proba(model: nn.Module, X: np.ndarray, batch: int = 65536) -> np.ndarray:
    model.eval()
    out = [torch.sigmoid(model(torch.from_numpy(X[i:i + batch]))).numpy() for i in range(0, len(X), batch)]
    return np.concatenate(out) if out else np.empty(0, dtype=np.float32)
