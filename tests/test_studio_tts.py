import io
import unittest
import wave
from unittest.mock import patch

from studio_tts import (
    DEFAULT_SPEAKERS,
    StudioTTSError,
    synthesize_qwen3_tts,
)


class FakeQwenModel:
    def __init__(self, samples=None, sample_rate=24000):
        self.calls = []
        self.samples = samples if samples is not None else [0.0, 0.25, -0.25, 1.0, -1.0]
        self.sample_rate = sample_rate

    def generate_custom_voice(self, **kwargs):
        self.calls.append(kwargs)
        return [self.samples], self.sample_rate


class StudioTTSTests(unittest.TestCase):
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

    def test_rejects_non_finite_and_boolean_audio_samples(self):
        for invalid_sample in (float("nan"), float("inf"), float("-inf"), True, "0.25", b"0.25", complex(0.25, 0)):
            with self.subTest(invalid_sample=invalid_sample):
                with self.assertRaisesRegex(StudioTTSError, "qwen_tts_invalid_audio_samples"):
                    synthesize_qwen3_tts(
                        "hello", language="en",
                        model=FakeQwenModel(samples=[0.0, invalid_sample]),
                    )

    def test_rejects_non_integral_or_boolean_sample_rates(self):
        for invalid_rate in (24000.5, True, 7999, 96001):
            with self.subTest(invalid_rate=invalid_rate):
                with self.assertRaisesRegex(StudioTTSError, "qwen_tts_invalid_sample_rate"):
                    synthesize_qwen3_tts(
                        "hello", language="en",
                        model=FakeQwenModel(sample_rate=invalid_rate),
                    )

    def test_rejects_audio_longer_than_one_minute(self):
        model = FakeQwenModel()
        with patch("studio_tts.MAX_AUDIO_SECONDS", 0.0001):
            with self.assertRaisesRegex(StudioTTSError, "qwen_tts_audio_exceeds_60_seconds"):
                synthesize_qwen3_tts("hello", language="ko", model=model)


if __name__ == "__main__":
    unittest.main()
