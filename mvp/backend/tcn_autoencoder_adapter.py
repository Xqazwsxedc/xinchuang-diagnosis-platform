"""Registry adapter for a trained TCN/1D CNN normal-data autoencoder."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch

from tcn_model import TcnAutoencoder


class TcnAutoencoderAdapter:
    def __init__(self, metadata: dict):
        model_dir = Path(metadata["modelDir"])
        self.metadata = metadata
        config = json.loads((model_dir / "training_config.json").read_text(encoding="utf-8"))
        scaler = json.loads((model_dir / "scaler.json").read_text(encoding="utf-8"))
        self.feature_count = int(metadata["featureCount"])
        self.window_size = int(metadata.get("windowSize", config.get("windowSize", 64)))
        self.mean = np.asarray(scaler["mean"], dtype=np.float32)
        self.std = np.asarray(scaler["std"], dtype=np.float32)
        self.std = np.where(self.std == 0, 1.0, self.std)
        if len(self.mean) != self.feature_count or len(self.std) != self.feature_count:
            raise ValueError("TCN scaler feature count does not match model metadata")
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = TcnAutoencoder(self.feature_count, int(config.get("hiddenChannels", 32)))
        payload = torch.load(model_dir / "checkpoint.pth", map_location=self.device, weights_only=False)
        state_dict = payload.get("state_dict", payload)
        self.model.load_state_dict(state_dict)
        self.model.to(self.device).eval()

    def validate(self, features: dict[str, list[float]], timestamps: list[int]) -> None:
        if len(features) != self.feature_count:
            raise ValueError(f"model requires exactly {self.feature_count} features, got {len(features)}")
        if len(timestamps) < 3:
            raise ValueError("at least 3 timestamps are required")
        if any(len(values) != len(timestamps) for values in features.values()):
            raise ValueError("every feature must contain one value per timestamp")
        if not np.isfinite(np.asarray(list(features.values()), dtype=float)).all():
            raise ValueError("feature values must be finite numbers")

    def _score(self, matrix: np.ndarray) -> np.ndarray:
        original_length = len(matrix)
        if original_length < self.window_size:
            matrix = np.concatenate([matrix, np.repeat(matrix[-1:], self.window_size - original_length, axis=0)])
        standardized = (matrix - self.mean) / self.std
        windows = np.lib.stride_tricks.sliding_window_view(standardized, self.window_size, axis=0).transpose(0, 2, 1)
        scores = np.zeros(len(matrix), dtype=np.float64)
        counts = np.zeros(len(matrix), dtype=np.float64)
        with torch.no_grad():
            for start in range(0, len(windows), 256):
                batch = torch.from_numpy(np.asarray(windows[start : start + 256], dtype=np.float32)).to(self.device)
                errors = ((self.model(batch) - batch) ** 2).mean(dim=-1).cpu().numpy()
                for offset, values in enumerate(errors):
                    begin = start + offset
                    scores[begin : begin + self.window_size] += values
                    counts[begin : begin + self.window_size] += 1
        return (scores / np.maximum(counts, 1))[:original_length]

    def predict(self, timestamps: list[int], features: dict[str, list[float]]) -> dict:
        self.validate(features, timestamps)
        keys = list(features)
        matrix = np.column_stack([features[key] for key in keys]).astype(np.float32)
        scores = self._score(matrix)
        cutoff = float(np.percentile(scores, 99.5))
        points = [{"index": i, "timestamp": int(timestamps[i]), "score": round(float(score), 8)} for i, score in enumerate(scores)]
        anomalies = [{"metricCode": "combined", "index": p["index"], "timestamp": p["timestamp"],
                      "value": float(matrix[p["index"], 0]), "score": p["score"]}
                     for p in points if p["score"] >= cutoff]
        return {"scores": points, "anomalies": anomalies, "cutoff": round(cutoff, 8)}

    def generate_demo(self, points: int = 180, seed: int = 7, inject_anomaly: bool = True) -> dict:
        rng = np.random.default_rng(seed)
        points = max(100, min(int(points), 2000))
        t = np.arange(points, dtype=np.float32)
        latent = 0.55 * np.sin(2 * np.pi * t / 1440) + 0.25 * np.sin(2 * np.pi * t / 240 + 0.35)
        matrix = np.column_stack([1 + (0.7 + i * 0.08) * latent + 0.12 * np.cos(t / (90 + i * 17)) + rng.normal(0, 0.05, points)
                                  for i in range(self.feature_count)]).astype(np.float32)
        if inject_anomaly:
            # Vary the injected fault with the demo seed so repeated refreshes
            # exercise different temporal locations and anomaly shapes.
            start = int(rng.integers(max(10, points // 4), min(points - 8, points * 3 // 4)))
            duration = int(rng.integers(3, 9))
            amplitude = float(rng.uniform(1.8, 3.8))
            channel_count = int(rng.integers(1, self.feature_count + 1))
            channels = rng.choice(self.feature_count, size=channel_count, replace=False)
            matrix[start : start + duration, channels] += amplitude
            if duration > 4 and rng.random() > 0.45:
                tail = min(start + duration + 2, points)
                matrix[start + duration : tail, channels] -= amplitude * 0.35
        timestamps = list(range(1_710_000_000, 1_710_000_000 + points * 60, 60))
        features = {f"metric_{i + 1:02d}": matrix[:, i].round(6).tolist() for i in range(self.feature_count)}
        return {"timestamps": timestamps, "features": features}
