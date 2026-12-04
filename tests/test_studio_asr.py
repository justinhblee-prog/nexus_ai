import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from studio_asr import StudioASRError, transcribe_with_whisperx


class FakeWhisperModel:
    def transcribe(self, audio, batch_size, language):
        return {
            "language": language,
            "segments": [{"start": 0.25, "end": 1.5, "text": " Hello world "}],
        }


class FakeWhisperX:
    def __init__(self, fail_alignment=False):
        self.fail_alignment = fail_alignment
        self.load_model = Mock(return_value=FakeWhisperModel())
        self.load_audio = Mock(return_value="decoded-audio")
        self.load_align_model = Mock(return_value=("align-model", {"language": "en"}))
        self.align = Mock(return_value={"segments": [{"start": 0.3, "end": 1.4, "text": "Hello world"}]})

    def load_audio(self, path):
        return self.load_audio_mock(path)

    @property
    def load_audio_mock(self):
        if not hasattr(self, "_audio_mock"):
            self._audio_mock = Mock(return_value="decoded-audio")
        return self._audio_mock


class StudioASRTests(unittest.TestCase):
    def audio_file(self, directory):
        path = Path(directory) / "source.wav"
        path.write_bytes(b"fake audio")
        return str(path)

    def test_transcription_returns_aligned_millisecond_cues(self):
        fake = FakeWhisperX()
        with tempfile.TemporaryDirectory() as directory:
            result = transcribe_with_whisperx(
                self.audio_file(directory),
                language="en",
                device="cpu",
                compute_type="int8",
                whisperx_module=fake,
            )
        self.assertEqual(result["language"], "en")
        self.assertTrue(result["alignment_used"])
        self.assertEqual(result["cues"][0]["start_ms"], 300)
        self.assertEqual(result["cues"][0]["end_ms"], 1400)
        self.assertEqual(result["cues"][0]["text"], "Hello world")
        fake.load_model.assert_called_once_with("base", "cpu", compute_type="int8", language="en")

    def test_falls_back_to_asr_segment_timestamps_when_alignment_unavailable(self):
        fake = FakeWhisperX()
        fake.load_align_model.side_effect = RuntimeError("aligner unavailable")
        with tempfile.TemporaryDirectory() as directory:
            result = transcribe_with_whisperx(
                self.audio_file(directory),
                language="ja",
                device="cpu",
                whisperx_module=fake,
            )
        self.assertFalse(result["alignment_used"])
        self.assertEqual(result["cues"][0]["start_ms"], 250)
        self.assertEqual(result["cues"][0]["end_ms"], 1500)

    def test_rejects_unsupported_language_and_missing_media(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self.audio_file(directory)
            with self.assertRaisesRegex(StudioASRError, "unsupported_asr_language"):
                transcribe_with_whisperx(path, language="fr", whisperx_module=FakeWhisperX())
            with self.assertRaisesRegex(StudioASRError, "asr_audio_file_not_found"):
                transcribe_with_whisperx(
                    str(Path(directory) / "missing.wav"), language="ko", whisperx_module=FakeWhisperX()
                )


if __name__ == "__main__":
    unittest.main()
