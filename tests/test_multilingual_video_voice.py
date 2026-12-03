import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import video_maker


class MultilingualVoiceTests(unittest.TestCase):
    def test_japanese_voice_profile_is_passed_to_edge_tts(self):
        async def write_audio(text, voice, rate, pitch, out_path):
            Path(out_path).write_bytes(b"x" * 700)

        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "voice.mp3")
            with patch.object(video_maker, "_synth_edge", new=AsyncMock(side_effect=write_audio)) as synth:
                video_maker.generate_announcer_audio(
                    "こんにちは", "NEXUS", path,
                    voice_settings={"voice_profile": "ja-JP-NanamiNeural", "voice_rate": 5, "voice_pitch": -1},
                )
            synth.assert_awaited_once_with("こんにちは", "ja-JP-NanamiNeural", "+5%", "-1Hz", path)
            self.assertGreater(Path(path).stat().st_size, 500)

    def test_english_voice_fallback_uses_english_language(self):
        fallback = Mock()
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / "voice.mp3")
            with patch.object(video_maker, "_synth_edge", side_effect=RuntimeError("offline")), \
                 patch.object(video_maker, "gTTS", return_value=fallback) as gtts:
                video_maker.generate_announcer_audio(
                    "Hello world", "NEXUS", path,
                    voice_settings={"voice_profile": "en-US-GuyNeural"},
                )
            gtts.assert_called_once_with(text="Hello world", lang="en")
            fallback.save.assert_called_once_with(path)

    def test_multilingual_caption_font_selector_has_safe_fallback(self):
        for language in ("ko-KR", "en-US", "ja-JP"):
            with self.subTest(language=language):
                self.assertIsNotNone(video_maker.get_caption_font(language, 32))


if __name__ == "__main__":
    unittest.main()
