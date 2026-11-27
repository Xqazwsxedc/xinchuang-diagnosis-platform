"""Adapter exposing the existing SMD Anomaly Transformer through the registry."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from model_core import AnomalyTransformerScorer


class AnomalyTransformerAdapter:
    def __init__(self, metadata: dict):
        model_dir = Path(metadata["modelDir"])
        self.metadata = metadata
        self.scorer = AnomalyTransformerScorer(
            model_dir / "checkpoint.pth", model_dir / "scaler.json"
        )

    def validate(self, features: dict[str, list[float]], timestamps: list[int]) -> None:
        expected = int(self.metadata["featureCount"])
        if len(features) != expected:
            raise ValueError(f"model requires exactly {expected} features, got {len(features)}")
        if len(timestamps) < 3:
            raise ValueError("at least 3 timestamps are required")
        if any(len(values) != len(timestamps) for values in features.values()):
            raise ValueError("every feature must contain one value per timestamp")
        if any(not np.isfinite(values).all() for values in (np.asarray(v, dtype=float) for v in features.values())):
            raise ValueError("feature values must be finite numbers")

    def predict(self, timestamps: list[int], features: dict[str, list[float]]) -> dict:
        self.validate(features, timestamps)
        keys = list(features)
        matrix = np.column_stack([features[key] for key in keys]).astype(np.float32)
        scores = self.scorer.detect(matrix)
        cutoff = float(np.percentile(scores, 99.5))
        points = [
            {"index": index, "timestamp": int(timestamps[index]), "score": round(float(score), 8)}
            for index, score in enumerate(scores)
        ]
        anomalies = [
            {
                "metricCode": "combined",
                "index": point["index"],
                "timestamp": point["timestamp"],
                "value": float(matrix[point["index"], 0]),
                "score": point["score"],
            }
            for point in points
            if point["score"] >= cutoff
        ]
        return {"scores": points, "anomalies": anomalies, "cutoff": round(cutoff, 8)}

    def generate_demo(self, points: int = 180, seed: int = 7, inject_anomaly: bool = True) -> dict:
        rng = np.random.default_rng(seed)
        points = max(100, min(int(points), 2000))
        timestamps = list(range(1_710_000_000, 1_710_000_000 + points * 60, 60))
        t = np.arange(points, dtype=np.float32)
        matrix = np.zeros((points, 38), dtype=np.float32)
        for column in range(38):
            matrix[:, column] = (
                0.4 * np.sin(t / (8.0 + column % 7))
                + 0.15 * np.cos(t / (17.0 + column % 5))
                + rng.normal(0, 0.08, points)
            )
        if inject_anomaly:
            # Use the seed to create a different fault position and shape on
            # every refresh instead of always marking the sequence midpoint.
            start = int(rng.integers(max(10, points // 4), min(points - 10, points * 3 // 4)))
            duration = int(rng.integers(3, 9))
            amplitude = float(rng.uniform(2.0, 4.2))
            first_channels = rng.choice(38, size=int(rng.integers(3, 10)), replace=False)
            matrix[start : start + duration, first_channels] += amplitude
            second_start = min(points - 3, start + int(rng.integers(10, 28)))
            second_duration = int(rng.integers(2, 5))
            second_channels = rng.choice(38, size=int(rng.integers(3, 8)), replace=False)
            matrix[second_start : second_start + second_duration, second_channels] -= amplitude * 0.8
        features = {f"metric_{index:02d}": matrix[:, index].round(6).tolist() for index in range(38)}
        return {"timestamps": timestamps, "features": features}

