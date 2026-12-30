import os
import threading
import gc
import sys
import types
from enum import Enum
from importlib.machinery import ModuleSpec
from typing import Optional


class ModelUnavailableError(RuntimeError):
    """真实模型未启用、加载失败或推理失败。"""

    def __init__(self, message: str, *, code: str = "model_unavailable", stage: str = "availability") -> None:
        super().__init__(message)
        self.code = code
        self.stage = stage


class LazyModelManager:
    """按任务懒加载模型，并用一把锁保证 4GB GPU 不同时加载两个模型。"""

    MODEL_NAMES = {
        "generate": "XGenerationLab/XiYanSQL-QwenCoder-3B-2502",
        "optimize": "Qwen/Qwen2.5-Coder-3B-Instruct",
    }

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model = None
        self._tokenizer = None
        self._task: Optional[str] = None

    def infer(self, task: str, prompt: str, max_tokens: int, num_candidates: int = 1) -> tuple[str | list[str], str]:
        if os.getenv("SQL_ENGINE_USE_LOCAL_MODEL", "0") != "1":
            raise ModelUnavailableError(
                "真实模型未启用，请设置 SQL_ENGINE_USE_LOCAL_MODEL=1。",
                code="model_disabled",
                stage="availability",
            )
        with self._lock:
            try:
                try:
                    self._load(task)
                except ModelUnavailableError:
                    raise
                except Exception as exc:
                    raise ModelUnavailableError(
                        f"真实模型加载失败：{exc}",
                        code="model_load_failed",
                        stage="model_loading",
                    ) from exc
                messages = [{"role": "user", "content": prompt}]
                inputs = None
                if self._tokenizer is not None:
                    if getattr(self._tokenizer, "chat_template", None):
                        rendered = self._tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                    else:
                        rendered = prompt
                    inputs = self._tokenizer(rendered, return_tensors="pt").to(self._model.device)
                generated: list[str] = []
                candidate_count = max(1, min(int(num_candidates), 3))
                for candidate_index in range(candidate_count):
                    sample = candidate_index > 0
                    if inputs is None:
                        completion = self._model.create_chat_completion(
                            messages=messages,
                            max_tokens=max_tokens,
                            temperature=0.7 if sample else 0.0,
                            top_p=0.9 if sample else 1.0,
                            repeat_penalty=1.0,
                        )
                        text = (completion["choices"][0]["message"]["content"] or "").strip()
                    else:
                        generation_kwargs = {
                            "max_new_tokens": max_tokens,
                            "min_new_tokens": min(4, max_tokens),
                            "do_sample": sample,
                            "repetition_penalty": 1.0,
                        }
                        if sample:
                            generation_kwargs.update(temperature=0.7, top_p=0.9)
                        output = self._model.generate(**inputs, **generation_kwargs)
                        generated_tokens = output[0][inputs["input_ids"].shape[-1]:]
                        text = self._tokenizer.decode(generated_tokens, skip_special_tokens=True).strip()
                        del output, generated_tokens
                        gc.collect()
                    if text:
                        generated.append(text)
                if not generated:
                    raise ModelUnavailableError(
                        "模型返回空结果。",
                        code="empty_model_output",
                        stage="inference",
                    )
                return (generated[0] if num_candidates <= 1 else generated), self.MODEL_NAMES[task]
            except ModelUnavailableError:
                raise
            except Exception as exc:
                self._release_current_model()
                raise ModelUnavailableError(
                    f"真实模型推理失败：{exc}",
                    code="model_inference_failed",
                    stage="inference",
                ) from exc

    def _load(self, task: str) -> None:
        if self._task == task and self._model is not None:
            return
        self._release_current_model()
        local_path = os.getenv("SQL_ENGINE_OPTIMIZE_MODEL_PATH") if task == "optimize" else None
        if local_path and local_path.lower().endswith(".gguf"):
            from llama_cpp import Llama

            self._model = Llama(model_path=local_path, n_ctx=0, verbose=False)
            self._task = task
            return

        import torch

        self._install_text_only_vision_compat()
        from transformers import AutoModelForCausalLM, AutoTokenizer

        model_name = self.MODEL_NAMES[task]
        model_source = local_path or model_name
        source_options = {"local_files_only": True} if local_path else {}
        self._tokenizer = AutoTokenizer.from_pretrained(model_source, **source_options)
        kwargs = {
            "device_map": "auto" if torch.cuda.is_available() else "cpu",
            "attn_implementation": "eager",
        }
        if torch.cuda.is_available():
            try:
                import bitsandbytes  # noqa: F401
                from transformers import BitsAndBytesConfig
                kwargs["quantization_config"] = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                    bnb_4bit_compute_dtype=torch.float16,
                )
                kwargs["torch_dtype"] = torch.float16
            except (ImportError, RuntimeError):
                kwargs["torch_dtype"] = torch.float16
        else:
            # Preserve the checkpoint dtype for the configured local model to fit in memory.
            kwargs["torch_dtype"] = "auto" if local_path else torch.float32
        self._model = AutoModelForCausalLM.from_pretrained(model_source, **source_options, **kwargs)
        self._task = task

    @staticmethod
    def _install_text_only_vision_compat() -> None:
        """绕过不兼容 torchvision 的视觉注册；Qwen SQL 模型只需要文本路径。"""
        if os.getenv("SQL_ENGINE_DISABLE_TORCHVISION", "0") != "1":
            return
        if "torchvision" in sys.modules:
            return

        class InterpolationMode(Enum):
            NEAREST = "nearest"
            NEAREST_EXACT = "nearest-exact"
            BOX = "box"
            BILINEAR = "bilinear"
            HAMMING = "hamming"
            BICUBIC = "bicubic"
            LANCZOS = "lanczos"

        torchvision = types.ModuleType("torchvision")
        transforms = types.ModuleType("torchvision.transforms")
        io_module = types.ModuleType("torchvision.io")
        transforms.InterpolationMode = InterpolationMode
        torchvision.transforms = transforms
        torchvision.io = io_module
        torchvision.__path__ = []
        torchvision.__spec__ = ModuleSpec("torchvision", loader=None, is_package=True)
        transforms.__spec__ = ModuleSpec("torchvision.transforms", loader=None)
        io_module.__spec__ = ModuleSpec("torchvision.io", loader=None)
        sys.modules["torchvision"] = torchvision
        sys.modules["torchvision.transforms"] = transforms
        sys.modules["torchvision.io"] = io_module

    def _release_current_model(self) -> None:
        self._model = None
        self._tokenizer = None
        self._task = None
        gc.collect()
        try:
            import torch
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.ipc_collect()
        except (ImportError, RuntimeError):
            pass
