"""Small causal-ish 1D convolutional autoencoder used by the training script."""

from __future__ import annotations

import torch
from torch import nn


class TcnAutoencoder(nn.Module):
    """Length-preserving dilated convolutional autoencoder.

    Inputs and outputs are shaped ``[batch, time, features]``. Dilated
    convolutions provide a wider temporal receptive field without recurrent
    state, keeping inference inexpensive for BentoML.
    """

    def __init__(self, feature_count: int, hidden_channels: int = 32) -> None:
        super().__init__()
        if feature_count < 1 or hidden_channels < 1:
            raise ValueError("feature_count and hidden_channels must be positive")
        self.feature_count = feature_count
        self.hidden_channels = hidden_channels
        self.encoder = nn.Sequential(
            nn.Conv1d(feature_count, hidden_channels, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.Conv1d(hidden_channels, hidden_channels, kernel_size=3, padding=2, dilation=2),
            nn.ReLU(),
            nn.Conv1d(hidden_channels, hidden_channels, kernel_size=3, padding=4, dilation=4),
            nn.ReLU(),
        )
        self.decoder = nn.Sequential(
            nn.Conv1d(hidden_channels, hidden_channels, kernel_size=3, padding=4, dilation=4),
            nn.ReLU(),
            nn.Conv1d(hidden_channels, hidden_channels, kernel_size=3, padding=2, dilation=2),
            nn.ReLU(),
            nn.Conv1d(hidden_channels, feature_count, kernel_size=3, padding=1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if x.ndim != 3:
            raise ValueError(f"expected [batch, time, features], got {tuple(x.shape)}")
        return self.decoder(self.encoder(x.transpose(1, 2))).transpose(1, 2)
