"""Inference-time definition for the trained TCN autoencoder."""
from __future__ import annotations

import torch
from torch import nn


class TcnAutoencoder(nn.Module):
    def __init__(self, feature_count: int, hidden_channels: int = 32) -> None:
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Conv1d(feature_count, hidden_channels, 3, padding=1), nn.ReLU(),
            nn.Conv1d(hidden_channels, hidden_channels, 3, padding=2, dilation=2), nn.ReLU(),
            nn.Conv1d(hidden_channels, hidden_channels, 3, padding=4, dilation=4), nn.ReLU(),
        )
        self.decoder = nn.Sequential(
            nn.Conv1d(hidden_channels, hidden_channels, 3, padding=4, dilation=4), nn.ReLU(),
            nn.Conv1d(hidden_channels, hidden_channels, 3, padding=2, dilation=2), nn.ReLU(),
            nn.Conv1d(hidden_channels, feature_count, 3, padding=1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.decoder(self.encoder(x.transpose(1, 2))).transpose(1, 2)
