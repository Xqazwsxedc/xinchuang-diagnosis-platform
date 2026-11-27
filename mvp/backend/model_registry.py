"""Hot-pluggable model registry for the MVP BentoML service."""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parent
MODELS_DIR = ROOT / "models"


def _load_symbol(path: str):
    module_name, symbol_name = path.split(":", 1)
    return getattr(importlib.import_module(module_name), symbol_name)


class ModelRegistry:
    def __init__(self, models_dir: Path = MODELS_DIR):
        self.models_dir = models_dir
        self._metadata: dict[str, dict[str, Any]] = {}
        self._adapters: dict[str, Any] = {}
        self.reload()

    def reload(self) -> None:
        self._metadata.clear()
        self._adapters.clear()
        for config_path in sorted(self.models_dir.glob("*/model.yaml")):
            metadata = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            code = metadata.get("modelCode")
            if not code or code in self._metadata:
                continue
            metadata["modelDir"] = str(config_path.parent)
            self._metadata[code] = metadata

    def list(self) -> list[dict[str, Any]]:
        return [self._public_metadata(value) for value in self._metadata.values()]

    def get_metadata(self, code: str) -> dict[str, Any]:
        if code not in self._metadata:
            raise KeyError(code)
        return self._public_metadata(self._metadata[code])

    def get_adapter(self, code: str):
        if code not in self._metadata:
            raise KeyError(code)
        if code not in self._adapters:
            metadata = self._metadata[code]
            adapter_cls = _load_symbol(metadata["adapter"])
            self._adapters[code] = adapter_cls(metadata)
        return self._adapters[code]

    @staticmethod
    def _public_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
        return {key: value for key, value in metadata.items() if key != "modelDir"}

