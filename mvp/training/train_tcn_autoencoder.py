"""Train the five-dimensional TCN/1D CNN normal-data autoencoder.

Example (server):
    python training/train_tcn_autoencoder.py \
      --data-dir /usr/work/synthetic-5d \
      --output-dir /usr/work/tcn-autoencoder
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset

try:
    from tcn_model import TcnAutoencoder
except ImportError:  # Allows `python training/train_tcn_autoencoder.py` from repo root.
    from training.tcn_model import TcnAutoencoder


class WindowDataset(Dataset):
    def __init__(self, values: np.ndarray, window_size: int, stride: int) -> None:
        if values.ndim != 2 or values.shape[0] < window_size:
            raise ValueError(f"values must be [time, features] with at least {window_size} rows")
        self.values = values
        self.window_size = window_size
        self.starts = np.arange(0, values.shape[0] - window_size + 1, stride, dtype=np.int64)

    def __len__(self) -> int:
        return len(self.starts)

    def __getitem__(self, index: int) -> torch.Tensor:
        start = int(self.starts[index])
        return torch.from_numpy(self.values[start : start + self.window_size])


def evaluate(model: nn.Module, loader: DataLoader, device: torch.device, criterion: nn.Module) -> float:
    model.eval()
    total, count = 0.0, 0
    with torch.no_grad():
        for batch in loader:
            batch = batch.to(device, non_blocking=True)
            loss = criterion(model(batch), batch)
            total += float(loss.item()) * batch.shape[0]
            count += batch.shape[0]
    return total / max(count, 1)


def set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train a TCN autoencoder on normal time-series data")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--window-size", type=int, default=64)
    parser.add_argument("--stride", type=int, default=4)
    parser.add_argument("--hidden-channels", type=int, default=32)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--patience", type=int, default=6)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=20261014)
    parser.add_argument("--device", choices=("auto", "cuda", "cpu"), default="auto")
    args = parser.parse_args()
    if args.window_size < 8 or args.stride < 1 or args.epochs < 1:
        parser.error("window-size must be >= 8, stride and epochs must be positive")

    set_seed(args.seed)
    if args.device == "cuda":
        device = torch.device("cuda")
    elif args.device == "cpu":
        device = torch.device("cpu")
    else:
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("--device cuda was requested, but CUDA is unavailable")

    data_dir = args.data_dir.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    train_raw = np.load(data_dir / "train.npy", mmap_mode="r").astype(np.float32)
    val_raw = np.load(data_dir / "validation.npy", mmap_mode="r").astype(np.float32)
    test_raw = np.load(data_dir / "test.npy", mmap_mode="r").astype(np.float32)
    feature_count = int(train_raw.shape[1])
    if any(array.ndim != 2 or array.shape[1] != feature_count for array in (val_raw, test_raw)):
        raise ValueError("train, validation and test must be [time, feature_count] with matching features")

    mean = train_raw.mean(axis=0, dtype=np.float64)
    std = train_raw.std(axis=0, dtype=np.float64)
    std[std < 1e-6] = 1.0
    train = ((train_raw - mean) / std).astype(np.float32)
    validation = ((val_raw - mean) / std).astype(np.float32)
    test = ((test_raw - mean) / std).astype(np.float32)
    train_loader = DataLoader(WindowDataset(train, args.window_size, args.stride), batch_size=args.batch_size, shuffle=True,
                              num_workers=0, pin_memory=device.type == "cuda")
    val_loader = DataLoader(WindowDataset(validation, args.window_size, args.stride), batch_size=args.batch_size, shuffle=False,
                            num_workers=0, pin_memory=device.type == "cuda")
    test_loader = DataLoader(WindowDataset(test, args.window_size, args.stride), batch_size=args.batch_size, shuffle=False,
                             num_workers=0, pin_memory=device.type == "cuda")
    model = TcnAutoencoder(feature_count, args.hidden_channels).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=1e-5)
    criterion = nn.MSELoss()
    best_val = float("inf")
    best_epoch = 0
    wait = 0
    history: list[dict[str, float]] = []
    started = time.time()
    print(f"device={device} features={feature_count} train_windows={len(train_loader.dataset)}")
    for epoch in range(1, args.epochs + 1):
        model.train()
        total, count = 0.0, 0
        for batch in train_loader:
            batch = batch.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(batch), batch)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total += float(loss.item()) * batch.shape[0]
            count += batch.shape[0]
        train_loss = total / max(count, 1)
        val_loss = evaluate(model, val_loader, device, criterion)
        history.append({"epoch": epoch, "trainLoss": train_loss, "validationLoss": val_loss})
        print(f"epoch {epoch:03d}/{args.epochs} train={train_loss:.6f} val={val_loss:.6f}")
        if val_loss < best_val:
            best_val, best_epoch, wait = val_loss, epoch, 0
            torch.save({"state_dict": model.state_dict(), "feature_count": feature_count,
                        "hidden_channels": args.hidden_channels, "window_size": args.window_size},
                       output_dir / "checkpoint.pth")
        else:
            wait += 1
            if wait >= args.patience:
                print(f"early stopping at epoch {epoch}")
                break

    checkpoint = torch.load(output_dir / "checkpoint.pth", map_location=device, weights_only=False)
    model.load_state_dict(checkpoint["state_dict"])
    test_loss = evaluate(model, test_loader, device, criterion)
    (output_dir / "scaler.json").write_text(json.dumps({"mean": mean.tolist(), "std": std.tolist()}, indent=2) + "\n", encoding="utf-8")
    config = {"modelType": "tcn-autoencoder", "featureCount": feature_count, "windowSize": args.window_size,
              "hiddenChannels": args.hidden_channels, "stride": args.stride, "seed": args.seed,
              "normalOnly": True, "device": str(device), "torchVersion": torch.__version__}
    (output_dir / "training_config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    metrics = {"bestEpoch": best_epoch, "bestValidationLoss": best_val, "testLoss": test_loss,
               "elapsedSeconds": time.time() - started, "history": history}
    (output_dir / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"outputDir": str(output_dir), "bestEpoch": best_epoch, "testLoss": test_loss}, indent=2))


if __name__ == "__main__":
    main()
