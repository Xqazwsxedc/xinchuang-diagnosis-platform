"""Generate reproducible five-feature normal time-series data.

The generated series are deliberately normal-only. Anomaly injection belongs in
the evaluation/demo stage so an autoencoder does not learn to reconstruct faults.
Each split is saved as a float32 NumPy array shaped ``[time, features]``.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


FEATURE_NAMES = ["metric_01", "metric_02", "metric_03", "metric_04", "metric_05"]


def generate_normal_series(length: int, seed: int, sample_rate_seconds: int = 60) -> tuple[np.ndarray, np.ndarray]:
    """Return timestamps and a normal 5-feature series with shape ``[length, 5]``."""
    if length < 1:
        raise ValueError("length must be positive")
    if sample_rate_seconds < 1:
        raise ValueError("sample_rate_seconds must be positive")

    rng = np.random.default_rng(seed)
    time = np.arange(length, dtype=np.float64)

    # Shared latent signals create realistic cross-feature correlation while
    # feature-specific periods and noise prevent all columns from being copies.
    daily = np.sin(2.0 * np.pi * time / 1440.0)
    medium = np.sin(2.0 * np.pi * time / 240.0 + 0.35)
    # Keep the normal process bounded and stationary across independently
    # generated splits. An unbounded time trend would make a 50k-point train
    # split have a very different scale from the shorter validation split.
    slow_cycle = 0.18 * np.sin(2.0 * np.pi * time / (14.0 * 1440.0) + 0.2)
    latent = 0.55 * daily + 0.25 * medium + slow_cycle

    loadings = np.asarray(
        [
            [0.95, 0.18],
            [0.72, -0.35],
            [1.10, 0.05],
            [0.58, 0.42],
            [0.86, -0.18],
        ],
        dtype=np.float64,
    )
    values = np.empty((length, len(FEATURE_NAMES)), dtype=np.float64)
    for feature_index in range(len(FEATURE_NAMES)):
        period = 90.0 + feature_index * 17.0
        phase = feature_index * 0.47
        local_cycle = 0.16 * np.cos(2.0 * np.pi * time / period + phase)
        local_trend = 0.08 * np.sin(2.0 * np.pi * time / (9.0 * 1440.0) + feature_index * 0.7)
        correlated = loadings[feature_index, 0] * latent
        correlated += loadings[feature_index, 1] * medium
        noise = rng.normal(0.0, 0.045 + feature_index * 0.004, size=length)
        values[:, feature_index] = 1.0 + correlated + local_cycle + local_trend + noise

    timestamps = np.arange(length, dtype=np.int64) * sample_rate_seconds + 1_710_000_000
    return timestamps, values.astype(np.float32)


def write_split(output_dir: Path, name: str, length: int, seed: int, sample_rate_seconds: int) -> dict:
    timestamps, values = generate_normal_series(length, seed, sample_rate_seconds)
    np.save(output_dir / f"{name}.npy", values)
    np.save(output_dir / f"{name}_timestamps.npy", timestamps)
    return {
        "name": name,
        "seed": seed,
        "points": length,
        "features": len(FEATURE_NAMES),
        "featureNames": FEATURE_NAMES,
        "valueFile": f"{name}.npy",
        "timestampFile": f"{name}_timestamps.npy",
        "valueShape": list(values.shape),
        "valueDtype": str(values.dtype),
        "valueMin": float(values.min()),
        "valueMax": float(values.max()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate normal 5-feature synthetic time-series data.")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).parent / "data" / "synthetic-5d")
    parser.add_argument("--train-points", type=int, default=50_000)
    parser.add_argument("--val-points", type=int, default=10_000)
    parser.add_argument("--test-points", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=20261014)
    parser.add_argument("--sample-rate-seconds", type=int, default=60)
    args = parser.parse_args()

    for value in (args.train_points, args.val_points, args.test_points):
        if value < 1:
            parser.error("all split point counts must be positive")
    args.output_dir.mkdir(parents=True, exist_ok=True)

    splits = [
        write_split(args.output_dir, "train", args.train_points, args.seed, args.sample_rate_seconds),
        write_split(args.output_dir, "validation", args.val_points, args.seed + 1, args.sample_rate_seconds),
        write_split(args.output_dir, "test", args.test_points, args.seed + 2, args.sample_rate_seconds),
    ]
    metadata = {
        "dataset": "synthetic-normal-5d-v1",
        "description": "Five correlated normal time-series features for TCN autoencoder training.",
        "normalOnly": True,
        "featureNames": FEATURE_NAMES,
        "featureCount": len(FEATURE_NAMES),
        "sampleRateSeconds": args.sample_rate_seconds,
        "baseSeed": args.seed,
        "splits": splits,
    }
    (args.output_dir / "metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(metadata, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()

