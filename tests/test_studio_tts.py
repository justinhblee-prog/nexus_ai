import io
import unittest
import wave
from unittest.mock import patch

from studio_tts import (
    DEFAULT_SPEAKERS,
    StudioTTSError,
    diagnose_tts_runtime,
    synthesize_qwen3_tts,
)


class FakeQwenModel:
    def __init__(self):
        self.calls = []

    def generate_custom_voice(self, **kwargs):
        self.calls.append(kwargs)
        return [[0.0, 0.25, -0.25, 1.0, -1.0]], 24000


class StudioTTSTests(unittest.TestCase):
    def test_local_tts_smoke_cli_is_syntax_valid(self):
        from pathlib import Path
        source = Path(__file__).resolve().parents[1] / "scripts" / "smoke_local_tts.py"
        compile(source.read_text(encoding="utf-8"), str(source), "exec")

    def test_runtime_diagnostics_do_not_load_weights_or_run_inference(self):
        class FakeCuda:
            @staticmethod
            def is_available():
                return True
            @staticmethod
            def get_device_name(index):
                return "Test CUDA GPU"
            @staticmethod
            def mem_get_info(index):
                return 5 * 1024**3, 8 * 1024**3
            @staticmethod
            def is_bf16_supported():
                return True

        class FakeTorch:
            cuda = FakeCuda()
            float32 = "float32"
            bfloat16 = "bfloat16"
            float16 = "float16"

        report = diagnose_tts_runtime(FakeTorch(), requested_device="auto")
        self.assertTrue(report["torch_installed"])
        self.assertTrue(report["cuda_available"])
        self.assertEqual(report["cuda_device_name"], "Test CUDA GPU")
        self.assertEqual(report["selected_device"], "cuda:0")
        self.assertFalse(report["model_weights_loaded"])
        self.assertFalse(report["inference_performed"])
        self.assertFalse(report["model_download_performed"])

    def test_runtime_diagnostics_fall_back_to_cpu_below_vram_threshold(self):
        class FakeCuda:
            @staticmethod
            def is_available():
                return True
            @staticmethod
            def mem_get_info(index):
                return 2 * 1024**3, 8 * 1024**3

        class FakeTorch:
            cuda = FakeCuda()
            float32 = "float32"
            bfloat16 = "bfloat16"
            float16 = "float16"

        report = diagnose_tts_runtime(FakeTorch(), requested_device="auto")
        self.assertEqual(report["selected_device"], "cpu")
        self.assertEqual(report["cuda_free_memory_mb"], 2048.0)
        self.assertFalse(report["inference_performed"])

    def test_generates_wav_with_default_korean_english_and_japanese_voices(self):
        for language, speaker in (("ko", "Sohee"), ("en", "Ryan"), ("ja", "Ono_Anna")):
            model = FakeQwenModel()
            result = synthesize_qwen3_tts(
                "NEXUS multilingual voice test",
                language=language,
                model=model,
            )
            self.assertEqual(result["speaker"], speaker)
            self.assertEqual(result["content_type"], "audio/wav")
            self.assertEqual(model.calls[0]["language"], {"ko": "Korean", "en": "English", "ja": "Japanese"}[language])
            self.assertEqual(model.calls[0]["speaker"], speaker)
            with wave.open(io.BytesIO(result["audio"]), "rb") as wav:
                self.assertEqual(wav.getnchannels(), 1)
                self.assertEqual(wav.getsampwidth(), 2)
                self.assertEqual(wav.getframerate(), 24000)
                self.assertEqual(wav.getnframes(), 5)

    def test_accepts_only_language_specific_builtin_speakers(self):
        with self.assertRaisesRegex(StudioTTSError, "unsupported_tts_speaker"):
            synthesize_qwen3_tts("hello", language="ko", speaker="Ryan", model=FakeQwenModel())
        self.assertEqual(DEFAULT_SPEAKERS["ja"], "Ono_Anna")

    def test_rejects_unsupported_language_and_invalid_text(self):
        model = FakeQwenModel()
        with self.assertRaisesRegex(StudioTTSError, "unsupported_tts_language"):
            synthesize_qwen3_tts("hello", language="fr", model=model)
        with self.assertRaisesRegex(StudioTTSError, "tts_text_must_be_between_1_and_450_characters"):
            synthesize_qwen3_tts(" ", language="ko", model=model)
        with self.assertRaisesRegex(StudioTTSError, "tts_text_must_be_between_1_and_450_characters"):
            synthesize_qwen3_tts("x" * 451, language="ko", model=model)
        self.assertEqual(model.calls, [])

    def test_rejects_audio_longer_than_one_minute(self):
        model = FakeQwenModel()
        with patch("studio_tts.MAX_AUDIO_SECONDS", 0.0001):
            with self.assertRaisesRegex(StudioTTSError, "qwen_tts_audio_exceeds_60_seconds"):
                synthesize_qwen3_tts("hello", language="ko", model=model)


    def test_rejects_non_finite_audio_samples(self):
        for sample in (float("nan"), float("inf"), float("-inf")):
            model = FakeQwenModel()
            model.generate_custom_voice = lambda **kwargs: ([[sample]], 24000)
            with self.subTest(sample=sample):
                with self.assertRaisesRegex(StudioTTSError, "qwen_tts_invalid_audio_samples"):
                    synthesize_qwen3_tts("hello", language="ko", model=model)


    def test_rejects_empty_audio_and_invalid_sample_rate(self):
        cases = (
            ([], 24000, "qwen_tts_returned_no_audio"),
            ([[0.0]], 7999, "qwen_tts_invalid_sample_rate"),
            ([[0.0]], 96001, "qwen_tts_invalid_sample_rate"),
        )
        for samples, rate, expected in cases:
            model = FakeQwenModel()
            model.generate_custom_voice = lambda **kwargs: (samples, rate)
            with self.subTest(expected=expected, rate=rate):
                with self.assertRaisesRegex(StudioTTSError, expected):
                    synthesize_qwen3_tts("hello", language="ko", model=model)

    def test_clamps_waveform_samples_to_pcm_range(self):
        model = FakeQwenModel()
        model.generate_custom_voice = lambda **kwargs: ([[-2.0, 2.0]], 24000)
        result = synthesize_qwen3_tts("hello", language="ko", model=model)
        with wave.open(io.BytesIO(result["audio"]), "rb") as wav:
            self.assertEqual(wav.readframes(2), b"\x01\x80\xff\x7f")


if __name__ == "__main__":
    unittest.main()
