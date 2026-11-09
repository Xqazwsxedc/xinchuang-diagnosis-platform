import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from sql_engine.model_manager import LazyModelManager


class FakeSequence(list):
    shape = (1, 2)


class FakeBatch(dict):
    def to(self, device):
        return self


class FakeTokenizer:
    chat_template = None

    def __call__(self, rendered, return_tensors):
        return FakeBatch(input_ids=FakeSequence([1, 2]))

    def decode(self, tokens, skip_special_tokens):
        return "SELECT 1;"


class FakeModel:
    device = "cpu"

    def __init__(self):
        self.generation_kwargs = None

    def generate(self, **kwargs):
        self.generation_kwargs = kwargs
        return [FakeSequence([1, 2, 3])]


class ModelManagerTests(unittest.TestCase):
    def test_gpu_load_uses_explicit_nf4_dtype_and_eager_attention(self):
        fake_torch = SimpleNamespace(
            cuda=SimpleNamespace(is_available=lambda: True),
            float16="float16",
        )
        model_loader = MagicMock()
        quantization = MagicMock()
        fake_transformers = SimpleNamespace(
            AutoModelForCausalLM=SimpleNamespace(from_pretrained=model_loader),
            AutoTokenizer=SimpleNamespace(from_pretrained=MagicMock()),
            BitsAndBytesConfig=quantization,
        )
        manager = LazyModelManager()
        with patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_transformers, "bitsandbytes": SimpleNamespace()}), patch.object(manager, "_release_current_model"), patch.object(manager, "_install_text_only_vision_compat"):
            manager._load("optimize")
        self.assertEqual("nf4", quantization.call_args.kwargs["bnb_4bit_quant_type"])
        self.assertTrue(quantization.call_args.kwargs["bnb_4bit_use_double_quant"])
        self.assertEqual("float16", model_loader.call_args.kwargs["torch_dtype"])
        self.assertEqual("eager", model_loader.call_args.kwargs["attn_implementation"])

    def test_generation_prevents_immediate_end_token_without_forcing_long_sql(self):
        model = FakeModel()
        manager = LazyModelManager()
        manager._model = model
        manager._tokenizer = FakeTokenizer()
        manager._task = "optimize"
        with patch.dict(os.environ, {"SQL_ENGINE_USE_LOCAL_MODEL": "1"}), patch.object(manager, "_load"):
            output, _ = manager.infer("optimize", "Return SQL", 128)

        self.assertEqual("SELECT 1;", output)
        self.assertGreaterEqual(model.generation_kwargs["min_new_tokens"], 1)
        self.assertLessEqual(model.generation_kwargs["min_new_tokens"], 4)
        self.assertEqual(1.0, model.generation_kwargs["repetition_penalty"])


if __name__ == "__main__":
    unittest.main()
