"""BentoML serving for the Anomaly Transformer (SMD checkpoint).

Run:
    bentoml serve anomaly_transformer_service:AnomalyTransformerAnomalyService --port 3001

Environment variables:
    AT_CHECKPOINT_PATH  path to SMD_checkpoint.pth
    AT_SCALER_PATH      path to anomaly_transformer_scaler.json / .npz
    AT_ANOMALY_RATIO    top fraction treated as anomaly (default 0.005)
"""

import os
import math
from pathlib import Path

import bentoml
from bentoml.exceptions import InvalidArgument
import numpy as np
from pydantic import BaseModel, Field, model_validator

from anomaly_transformer_model import AnomalyTransformerScorer


class TimeSeriesRequest(BaseModel):
    contractVersion: str = "1.0"
    requestId: str = Field(min_length=1)
    modelCode: str = "anomaly-transformer-smd"
    timestamps: list[int] = Field(min_length=1000, max_length=1000)
    features: dict[str, list[float]] = Field(min_length=1, max_length=64)
    threshold: float = Field(default=1.5, gt=0)

    @model_validator(mode="after")
    def validate_feature_lengths(self):
        if self.contractVersion != "1.0":
            raise ValueError("unsupported contractVersion")
        expected = len(self.timestamps)
        if any(len(values) != expected for values in self.features.values()):
            raise ValueError("each feature must contain one value per timestamp")
        if any(not math.isfinite(value) for values in self.features.values() for value in values):
            raise ValueError("features must be finite")
        if any(right <= left for left, right in zip(self.timestamps, self.timestamps[1:])):
            raise ValueError("timestamps must be strictly increasing")
        return self


class AnomalyPoint(BaseModel):
    metricCode: str
    index: int
    timestamp: int
    value: float
    score: float


class TimeSeriesResponse(BaseModel):
    contractVersion: str
    requestId: str
    engine: str
    modelCode: str
    modelVersion: str
    pointCount: int
    anomalies: list[AnomalyPoint]
    scores: list[float]
    scoreThreshold: float


@bentoml.service(name="anomaly-transformer-anomaly")
class AnomalyTransformerAnomalyService:
    def __init__(self):
        checkpoint = Path(
            os.environ.get(
                "AT_CHECKPOINT_PATH",
                "checkpoints/SMD_checkpoint.pth",
            )
        )
        scaler = Path(
            os.environ.get(
                "AT_SCALER_PATH",
                "anomaly_transformer_scaler.json",
            )
        )
        self.anomaly_ratio = float(os.environ.get("AT_ANOMALY_RATIO", "0.005"))
        if not math.isfinite(self.anomaly_ratio) or not 0 < self.anomaly_ratio < 1:
            raise ValueError("AT_ANOMALY_RATIO must be between 0 and 1")
        self.scorer = AnomalyTransformerScorer(checkpoint, scaler)

    @bentoml.api
    def predict(self, request: TimeSeriesRequest, /) -> TimeSeriesResponse:
        if request.modelCode != "anomaly-transformer-smd":
            raise InvalidArgument("unsupported modelCode for Anomaly Transformer")
        keys = [f"f{i:02d}" for i in range(1, 39)]
        if set(request.features) != set(keys):
            raise InvalidArgument("Anomaly Transformer requires f01 through f38")
        matrix = np.column_stack([request.features[key] for key in keys])
        scores = self.scorer.detect(matrix)
        if np.shape(scores) != (len(request.timestamps),) or not np.isfinite(scores).all():
            raise InvalidArgument("Anomaly Transformer returned non-finite scores")

        cutoff = float(np.percentile(scores, (1.0 - self.anomaly_ratio) * 100.0))

        anomalies: list[AnomalyPoint] = []
        for index, timestamp in enumerate(request.timestamps):
            if scores[index] >= cutoff:
                anomalies.append(
                    AnomalyPoint(
                        metricCode="combined",
                        index=index,
                        timestamp=timestamp,
                        value=float(matrix[index, 0]),
                        score=float(scores[index]),
                    )
                )

        return TimeSeriesResponse(
            contractVersion=request.contractVersion,
            requestId=request.requestId,
            engine="BentoML",
            modelCode=request.modelCode,
            modelVersion="anomaly-transformer-smd-1.0.0",
            pointCount=len(request.timestamps),
            anomalies=anomalies,
            scores=[float(score) for score in scores],
            scoreThreshold=cutoff,
        )
