import os
import unittest
from unittest.mock import patch

from studio_tts import StudioTTSError, _minimum_free_vram_bytes, _resolve_device


class FakeCuda:
    def __init__(self, *, available=True, free_bytes=8 * 1024**3, bf16=False, fail_memory=False):
        self.available = available
        self.free_bytes = free_bytes
        self.bf16 = bf16
        self.fail_memory = fail_memory
        self.memory_queries = 0

    def is_available(self):
        return self.available

    def mem_get_info(self, device=0):
        self.memory_queries += 1
        if self.fail_memory:
            raise RuntimeError("memory query unavailable")
        return self.free_bytes, 8 * 1024**3

    def is_bf16_supported(self):
        return self.bf16


class FakeTorch:
    float32 = "float32"
    float16 = "float16"
    bfloat16 = "bfloat16"

    def __init__(self, cuda):
        self.cuda = cuda


class StudioTTSDeviceTests(unittest.TestCase):
    def test_auto_uses_cuda_when_free_vram_meets_default_four_gib_threshold(self):
        torch = FakeTorch(FakeCuda(free_bytes=4 * 1024**3))
        with patch.dict(os.environ, {}, clear=True):
            device, dtype = _resolve_device(torch, "auto")
        self.assertEqual((device, dtype), ("cuda:0", "float16"))
        self.assertEqual(torch.cuda.memory_queries, 1)

    def test_auto_falls_back_to_cpu_when_free_vram_is_below_threshold(self):
        torch = FakeTorch(FakeCuda(free_bytes=3 * 1024**3))
        with patch.dict(os.environ, {}, clear=True):
            device, dtype = _resolve_device(torch, "auto")
        self.assertEqual((device, dtype), ("cpu", "float32"))

    def test_auto_honors_configured_threshold(self):
        torch = FakeTorch(FakeCuda(free_bytes=3 * 1024**3))
        with patch.dict(os.environ, {"NEXUS_QWEN_TTS_MIN_FREE_VRAM_MB": "2048"}):
            device, dtype = _resolve_device(torch, "auto")
        self.assertEqual((device, dtype), ("cuda:0", "float16"))

    def test_vram_threshold_falls_back_to_safe_default_when_configuration_is_invalid(self):
        with patch.dict(os.environ, {"NEXUS_QWEN_TTS_MIN_FREE_VRAM_MB": "not-a-number"}):
            self.assertEqual(_minimum_free_vram_bytes(), 4096 * 1024**2)

    def test_vram_threshold_is_clamped_to_safe_minimum_and_maximum(self):
        with patch.dict(os.environ, {"NEXUS_QWEN_TTS_MIN_FREE_VRAM_MB": "1"}):
            self.assertEqual(_minimum_free_vram_bytes(), 512 * 1024**2)
        with patch.dict(os.environ, {"NEXUS_QWEN_TTS_MIN_FREE_VRAM_MB": "999999"}):
            self.assertEqual(_minimum_free_vram_bytes(), 32768 * 1024**2)

    def test_auto_falls_back_to_cpu_when_vram_query_fails(self):
        torch = FakeTorch(FakeCuda(fail_memory=True))
        with patch.dict(os.environ, {}, clear=True):
            device, dtype = _resolve_device(torch, "auto")
        self.assertEqual((device, dtype), ("cpu", "float32"))

    def test_explicit_cuda_bypasses_auto_memory_threshold(self):
        torch = FakeTorch(FakeCuda(free_bytes=512 * 1024**2, bf16=True))
        with patch.dict(os.environ, {}, clear=True):
            device, dtype = _resolve_device(torch, "cuda")
        self.assertEqual((device, dtype), ("cuda:0", "bfloat16"))
        self.assertEqual(torch.cuda.memory_queries, 0)

    def test_cpu_never_queries_cuda_memory(self):
        torch = FakeTorch(FakeCuda())
        device, dtype = _resolve_device(torch, "cpu")
        self.assertEqual((device, dtype), ("cpu", "float32"))
        self.assertEqual(torch.cuda.memory_queries, 0)

    def test_auto_uses_cpu_when_cuda_is_unavailable(self):
        torch = FakeTorch(FakeCuda(available=False))
        device, dtype = _resolve_device(torch, "auto")
        self.assertEqual((device, dtype), ("cpu", "float32"))

    def test_invalid_device_is_rejected(self):
        torch = FakeTorch(FakeCuda())
        with self.assertRaisesRegex(StudioTTSError, "unsupported_tts_device"):
            _resolve_device(torch, "tpu")


if __name__ == "__main__":
    unittest.main()
