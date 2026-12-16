import unittest

from voice_profiles import (
    SUPPORTED_EDGE_VOICES,
    resolve_voice_settings,
    voice_settings_for_locale,
)


class MultilingualVoiceTests(unittest.TestCase):
    def test_japanese_voice_profile_is_resolved_for_edge_tts(self):
        voice, rate, pitch, fallback = resolve_voice_settings(
            "NEXUS", {"voice_profile": "ja-JP-NanamiNeural", "voice_rate": 5, "voice_pitch": -1}
        )
        self.assertEqual((voice, rate, pitch, fallback), ("ja-JP-NanamiNeural", "+5%", "-1Hz", "ja"))

    def test_english_voice_fallback_uses_english_language(self):
        voice, _, _, fallback = resolve_voice_settings(
            "NEXUS", {"voice_profile": "en-US-GuyNeural"}
        )
        self.assertEqual(voice, "en-US-GuyNeural")
        self.assertEqual(fallback, "en")

    def test_unsupported_voice_uses_safe_korean_default(self):
        voice, _, _, fallback = resolve_voice_settings(
            "NEXUS", {"voice_profile": "unsupported-voice"}
        )
        self.assertEqual(voice, "ko-KR-SunHiNeural")
        self.assertEqual(fallback, "ko")
        self.assertNotIn("unsupported-voice", SUPPORTED_EDGE_VOICES)

    def test_platform_locale_selects_matching_voice_and_caption_language(self):
        base = {"voice_profile": "ko-KR-InJoonNeural", "caption_language": "ko-KR", "voice_rate": 8}
        english = voice_settings_for_locale(base, "en-GB")
        japanese = voice_settings_for_locale(base, "ja-JP")
        korean = voice_settings_for_locale(base, "ko-KR")
        self.assertEqual(english["voice_profile"], "en-US-JennyNeural")
        self.assertEqual(english["caption_language"], "en-US")
        self.assertEqual(japanese["voice_profile"], "ja-JP-NanamiNeural")
        self.assertEqual(japanese["caption_language"], "ja-JP")
        self.assertEqual(korean["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(english["voice_rate"], 8)
        self.assertEqual(base["voice_profile"], "ko-KR-InJoonNeural")

    def test_studio_render_prefers_explicit_locale_dub_track(self):
        from pathlib import Path

        source = Path("video_maker.py").read_text(encoding="utf-8")
        self.assertIn('selected_audio_locale = str(project_document.get("render_language") or (voice_settings or {}).get("caption_language", "ko-KR")).split("-")[0].lower()', source)
        self.assertIn('and str(track.get("language") or "").split("-")[0].lower() == selected_audio_locale', source)
        self.assertIn('if full_script and not has_locale_dub else None', source)

    def test_platform_locale_preserves_matching_custom_voice(self):
        result = voice_settings_for_locale({"voice_profile": "ja-JP-KeitaNeural"}, "ja-JP")
        self.assertEqual(result["voice_profile"], "ja-JP-KeitaNeural")


if __name__ == "__main__":
    unittest.main()
