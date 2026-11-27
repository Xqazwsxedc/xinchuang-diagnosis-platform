"""Self-contained Anomaly Transformer scorer for BentoML serving.

This is a device-aware port of the model in the standalone
thuml/Anomaly-Transformer repository. It removes the hard-coded
``.cuda()`` calls so the same code runs on CPU or GPU.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F


class TriangularCausalMask:
    def __init__(self, batch_size: int, length: int, device: str = "cpu"):
        mask_shape = [batch_size, 1, length, length]
        with torch.no_grad():
            self._mask = torch.triu(
                torch.ones(mask_shape, dtype=torch.bool), diagonal=1
            ).to(device)

    @property
    def mask(self) -> torch.Tensor:
        return self._mask


class AnomalyAttention(nn.Module):
    def __init__(
        self,
        win_size: int,
        mask_flag: bool = True,
        scale=None,
        attention_dropout: float = 0.0,
        output_attention: bool = False,
    ):
        super().__init__()
        self.scale = scale
        self.mask_flag = mask_flag
        self.output_attention = output_attention
        self.dropout = nn.Dropout(attention_dropout)
        distances = torch.zeros((win_size, win_size))
        for i in range(win_size):
            for j in range(win_size):
                distances[i][j] = abs(i - j)
        self.distances = distances

    def forward(self, queries, keys, values, sigma, attn_mask):
        batch_size, length, heads, dim = queries.shape
        _, _, _, value_dim = values.shape
        scale = self.scale or 1.0 / math.sqrt(dim)

        scores = torch.einsum("blhe,bshe->bhls", queries, keys)
        if self.mask_flag:
            if attn_mask is None:
                attn_mask = TriangularCausalMask(
                    batch_size, length, device=queries.device
                )
            scores.masked_fill_(attn_mask.mask, -np.inf)
        attn = scale * scores

        sigma = sigma.transpose(1, 2)
        window_size = attn.shape[-1]
        sigma = torch.sigmoid(sigma * 5) + 1e-5
        sigma = torch.pow(3, sigma) - 1
        sigma = sigma.unsqueeze(-1).repeat(1, 1, 1, window_size)
        prior = (
            self.distances.to(queries.device)
            .unsqueeze(0)
            .unsqueeze(0)
            .repeat(sigma.shape[0], sigma.shape[1], 1, 1)
        )
        prior = 1.0 / (math.sqrt(2 * math.pi) * sigma) * torch.exp(
            -(prior**2) / 2.0 / (sigma**2)
        )

        series = self.dropout(torch.softmax(attn, dim=-1))
        values_out = torch.einsum("bhls,bshd->blhd", series, values)

        if self.output_attention:
            return values_out.contiguous(), series, prior, sigma
        return values_out.contiguous(), None


class AttentionLayer(nn.Module):
    def __init__(self, attention, d_model: int, n_heads: int):
        super().__init__()
        d_keys = d_model // n_heads
        d_values = d_model // n_heads
        self.norm = nn.LayerNorm(d_model)
        self.inner_attention = attention
        self.query_projection = nn.Linear(d_model, d_keys * n_heads)
        self.key_projection = nn.Linear(d_model, d_keys * n_heads)
        self.value_projection = nn.Linear(d_model, d_values * n_heads)
        self.sigma_projection = nn.Linear(d_model, n_heads)
        self.out_projection = nn.Linear(d_values * n_heads, d_model)
        self.n_heads = n_heads

    def forward(self, queries, keys, values, attn_mask):
        batch_size, length, _ = queries.shape
        _, _, _ = keys.shape
        heads = self.n_heads
        x = queries
        queries = self.query_projection(queries).view(batch_size, length, heads, -1)
        keys = self.key_projection(keys).view(batch_size, keys.shape[1], heads, -1)
        values = self.value_projection(values).view(
            batch_size, values.shape[1], heads, -1
        )
        sigma = self.sigma_projection(x).view(batch_size, length, heads)

        out, series, prior, sigma = self.inner_attention(
            queries, keys, values, sigma, attn_mask
        )
        out = out.view(batch_size, length, -1)
        return self.out_projection(out), series, prior, sigma


class EncoderLayer(nn.Module):
    def __init__(
        self,
        attention,
        d_model: int,
        d_ff: int | None = None,
        dropout: float = 0.1,
        activation: str = "relu",
    ):
        super().__init__()
        d_ff = d_ff or 4 * d_model
        self.attention = attention
        self.conv1 = nn.Conv1d(in_channels=d_model, out_channels=d_ff, kernel_size=1)
        self.conv2 = nn.Conv1d(in_channels=d_ff, out_channels=d_model, kernel_size=1)
        self.norm1 = nn.LayerNorm(d_model)
        self.norm2 = nn.LayerNorm(d_model)
        self.dropout = nn.Dropout(dropout)
        self.activation = F.relu if activation == "relu" else F.gelu

    def forward(self, x, attn_mask=None):
        new_x, attn, mask, sigma = self.attention(x, x, x, attn_mask=attn_mask)
        x = x + self.dropout(new_x)
        y = x = self.norm1(x)
        y = self.dropout(self.activation(self.conv1(y.transpose(-1, 1))))
        y = self.dropout(self.conv2(y).transpose(-1, 1))
        return self.norm2(x + y), attn, mask, sigma


class Encoder(nn.Module):
    def __init__(self, attn_layers, norm_layer=None):
        super().__init__()
        self.attn_layers = nn.ModuleList(attn_layers)
        self.norm = norm_layer

    def forward(self, x, attn_mask=None):
        series_list = []
        prior_list = []
        sigma_list = []
        for attn_layer in self.attn_layers:
            x, series, prior, sigma = attn_layer(x, attn_mask=attn_mask)
            series_list.append(series)
            prior_list.append(prior)
            sigma_list.append(sigma)
        if self.norm is not None:
            x = self.norm(x)
        return x, series_list, prior_list, sigma_list


class PositionalEmbedding(nn.Module):
    def __init__(self, d_model: int, max_len: int = 5000):
        super().__init__()
        pe = torch.zeros(max_len, d_model).float()
        pe.requires_grad = False
        position = torch.arange(0, max_len).float().unsqueeze(1)
        div_term = (
            torch.arange(0, d_model, 2).float()
            * -(math.log(10000.0) / d_model)
        ).exp()
        pe[:, 0::2] = torch.sin(position * div_term)
        pe[:, 1::2] = torch.cos(position * div_term)
        pe = pe.unsqueeze(0)
        self.register_buffer("pe", pe)

    def forward(self, x):
        return self.pe[:, : x.size(1)]


class TokenEmbedding(nn.Module):
    def __init__(self, c_in: int, d_model: int):
        super().__init__()
        padding = 1
        self.tokenConv = nn.Conv1d(
            in_channels=c_in,
            out_channels=d_model,
            kernel_size=3,
            padding=padding,
            padding_mode="circular",
            bias=False,
        )
        for module in self.modules():
            if isinstance(module, nn.Conv1d):
                nn.init.kaiming_normal_(
                    module.weight, mode="fan_in", nonlinearity="leaky_relu"
                )

    def forward(self, x):
        x = self.tokenConv(x.permute(0, 2, 1)).transpose(1, 2)
        return x


class DataEmbedding(nn.Module):
    def __init__(self, c_in: int, d_model: int, dropout: float = 0.0):
        super().__init__()
        self.value_embedding = TokenEmbedding(c_in=c_in, d_model=d_model)
        self.position_embedding = PositionalEmbedding(d_model=d_model)
        self.dropout = nn.Dropout(p=dropout)

    def forward(self, x):
        x = self.value_embedding(x) + self.position_embedding(x)
        return self.dropout(x)


class AnomalyTransformer(nn.Module):
    def __init__(
        self,
        win_size: int,
        enc_in: int,
        c_out: int,
        d_model: int = 512,
        n_heads: int = 8,
        e_layers: int = 3,
        d_ff: int = 512,
        dropout: float = 0.0,
        activation: str = "gelu",
        output_attention: bool = True,
    ):
        super().__init__()
        self.output_attention = output_attention
        self.embedding = DataEmbedding(enc_in, d_model, dropout)
        self.encoder = Encoder(
            [
                EncoderLayer(
                    AttentionLayer(
                        AnomalyAttention(
                            win_size,
                            False,
                            attention_dropout=dropout,
                            output_attention=output_attention,
                        ),
                        d_model,
                        n_heads,
                    ),
                    d_model,
                    d_ff,
                    dropout=dropout,
                    activation=activation,
                )
                for _ in range(e_layers)
            ],
            norm_layer=torch.nn.LayerNorm(d_model),
        )
        self.projection = nn.Linear(d_model, c_out, bias=True)

    def forward(self, x):
        enc_out = self.embedding(x)
        enc_out, series, prior, sigmas = self.encoder(enc_out)
        enc_out = self.projection(enc_out)
        if self.output_attention:
            return enc_out, series, prior, sigmas
        return enc_out


def my_kl_loss(p: torch.Tensor, q: torch.Tensor) -> torch.Tensor:
    res = p * (torch.log(p + 0.0001) - torch.log(q + 0.0001))
    return torch.mean(torch.sum(res, dim=-1), dim=1)


class AnomalyTransformerScorer:
    def __init__(
        self,
        checkpoint_path: str | Path,
        scaler_path: str | Path,
        win_size: int = 100,
        temperature: float = 50.0,
        device: str | None = None,
    ):
        self.win_size = win_size
        self.temperature = temperature
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")

        self.scaler_mean, self.scaler_scale = self._load_scaler(scaler_path)
        self.n_features_in = len(self.scaler_mean)

        self.model = AnomalyTransformer(
            win_size=win_size,
            enc_in=self.n_features_in,
            c_out=self.n_features_in,
            e_layers=3,
        )
        state_dict = torch.load(
            checkpoint_path, map_location=self.device, weights_only=True
        )
        self.model.load_state_dict(state_dict)
        self.model.eval()
        self.model.to(self.device)

    @staticmethod
    def _load_scaler(scaler_path: str | Path):
        scaler_path = Path(scaler_path)
        if scaler_path.suffix == ".npz":
            data = np.load(scaler_path)
            mean = data["mean"].astype(np.float32)
            scale = data["scale"].astype(np.float32)
        else:
            payload = json.loads(scaler_path.read_text(encoding="utf-8"))
            mean = np.asarray(payload["mean"], dtype=np.float32)
            scale = np.asarray(payload["scale"], dtype=np.float32)
        scale = np.where(scale == 0.0, 1.0, scale)
        return mean, scale

    def _window_scores(self, window_batch: torch.Tensor) -> torch.Tensor:
        input_tensor = window_batch.float().to(self.device)
        with torch.no_grad():
            output, series, prior, _ = self.model(input_tensor)
        loss = torch.mean((input_tensor - output) ** 2, dim=-1)
        series_loss = 0.0
        prior_loss = 0.0
        for u in range(len(prior)):
            normalized_prior = prior[u] / prior[u].sum(dim=-1, keepdim=True).clamp(
                min=1e-12
            )
            if u == 0:
                series_loss = (
                    my_kl_loss(series[u], normalized_prior.detach())
                    * self.temperature
                )
                prior_loss = (
                    my_kl_loss(normalized_prior, series[u].detach())
                    * self.temperature
                )
            else:
                series_loss += (
                    my_kl_loss(series[u], normalized_prior.detach())
                    * self.temperature
                )
                prior_loss += (
                    my_kl_loss(normalized_prior, series[u].detach())
                    * self.temperature
                )
        metric = torch.softmax((-series_loss - prior_loss), dim=-1)
        return metric * loss

    def detect(self, series: np.ndarray) -> np.ndarray:
        """Return per-point anomaly scores for ``series`` shaped ``(T, C)``."""
        if series.ndim != 2 or series.shape[1] != self.n_features_in:
            raise ValueError(
                f"series must have shape (T, {self.n_features_in}), got {series.shape}"
            )
        original_length = series.shape[0]
        if original_length < self.win_size:
            padded = np.concatenate(
                [
                    series,
                    np.repeat(series[-1:], self.win_size - original_length, axis=0),
                ],
                axis=0,
            )
        else:
            padded = series

        standardized = (padded - self.scaler_mean) / self.scaler_scale
        windows = np.lib.stride_tricks.sliding_window_view(
            standardized, self.win_size, axis=0
        )
        windows = windows.transpose(0, 2, 1)

        score_acc = np.zeros(padded.shape[0], dtype=np.float64)
        count_acc = np.zeros(padded.shape[0], dtype=np.float64)
        batch_size = 256
        for start in range(0, windows.shape[0], batch_size):
            chunk_array = np.array(
                windows[start : start + batch_size], dtype=np.float32, copy=True
            )
            chunk = torch.from_numpy(chunk_array)
            window_scores = self._window_scores(chunk).detach().cpu().numpy()
            for offset, scores in enumerate(window_scores):
                begin = start + offset
                score_acc[begin : begin + self.win_size] += scores
                count_acc[begin : begin + self.win_size] += 1.0

        scores = score_acc / np.maximum(count_acc, 1.0)
        return scores[:original_length]
