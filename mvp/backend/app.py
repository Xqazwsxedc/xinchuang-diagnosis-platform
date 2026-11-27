"""BentoML MVP service with a model registry and stable JSON contract."""
from __future__ import annotations

import time
from typing import Any

import bentoml
from pydantic import BaseModel, Field

from model_registry import ModelRegistry


class PredictRequest(BaseModel):
    requestId: str = Field(min_length=1)
    modelCode: str = Field(min_length=1)
    timestamps: list[int] = Field(min_length=3)
    features: dict[str, list[float]] = Field(min_length=1)


class DemoRequest(BaseModel):
    modelCode: str = Field(min_length=1)
    points: int = Field(default=180, ge=100, le=2000)
    seed: int = Field(default=7)
    injectAnomaly: bool = True


@bentoml.service(name="mvp-model-platform")
class MvpModelService:
    def __init__(self):
        self.registry = ModelRegistry()

    @bentoml.api
    def models(self) -> dict[str, Any]:
        self.registry.reload()
        return {"models": self.registry.list()}

    @bentoml.api
    def demo(self, request: DemoRequest) -> dict[str, Any]:
        adapter = self.registry.get_adapter(request.modelCode)
        return {"modelCode": request.modelCode, "data": adapter.generate_demo(request.points, request.seed, request.injectAnomaly)}

    @bentoml.api
    def predict(self, request: PredictRequest) -> dict[str, Any]:
        started = time.perf_counter()
        adapter = self.registry.get_adapter(request.modelCode)
        result = adapter.predict(request.timestamps, request.features)
        return {
            "contractVersion": "1.0",
            "requestId": request.requestId,
            "engine": "BentoML",
            "modelCode": request.modelCode,
            "modelVersion": adapter.metadata.get("version", "unknown"),
            "pointCount": len(request.timestamps),
            "durationMs": round((time.perf_counter() - started) * 1000, 2),
            **result,
        }

