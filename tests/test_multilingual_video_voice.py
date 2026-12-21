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
        # A male selection stays male when a platform needs another language.
        self.assertEqual(english["voice_profile"], "en-US-GuyNeural")
        self.assertEqual(english["caption_language"], "en-US")
        self.assertEqual(japanese["voice_profile"], "ja-JP-KeitaNeural")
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


    def test_catalog_offers_several_korean_voices_of_each_gender(self):
        from voice_profiles import VOICE_CATALOG, voice_supports_language

        korean = [(voice, gender) for voice, gender, _ in VOICE_CATALOG if voice_supports_language(voice, "ko")]
        self.assertGreaterEqual(sum(1 for _, g in korean if g == "male"), 4)
        self.assertGreaterEqual(sum(1 for _, g in korean if g == "female"), 4)

    def test_female_selection_stays_female_across_locales(self):
        english = voice_settings_for_locale({"voice_profile": "ko-KR-SunHiNeural"}, "en-US")
        self.assertEqual(english["voice_profile"], "en-US-JennyNeural")

    def test_multilingual_voice_is_kept_for_other_locales(self):
        result = voice_settings_for_locale({"voice_profile": "en-US-AndrewMultilingualNeural"}, "ja-JP")
        self.assertEqual(result["voice_profile"], "en-US-AndrewMultilingualNeural")
        voice, _, _, fallback = resolve_voice_settings("NEXUS", {"voice_profile": "en-US-AndrewMultilingualNeural", "caption_language": "ko-KR"})
        self.assertEqual((voice, fallback), ("en-US-AndrewMultilingualNeural", "ko"))

    def test_explicit_voice_is_never_silently_replaced_by_gtts(self):
        import importlib
        import sys
        import tempfile
        from unittest.mock import MagicMock, patch

        # CI installs only the API dependencies, so stub the heavy render libraries.
        stubs = {name: MagicMock() for name in ("openai", "edge_tts", "gtts", "moviepy")}
        with patch.dict(sys.modules, stubs):
            sys.modules.pop("video_maker", None)
            video_maker = importlib.import_module("video_maker")
        sys.modules.pop("video_maker", None)
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(video_maker, "_synth_edge", side_effect=OSError("blocked")), \
                patch.object(video_maker, "gTTS") as gtts:
            with self.assertRaises(video_maker.VoiceSynthesisError):
                video_maker.generate_announcer_audio("안녕하세요", "NEXUS", folder + "/v.mp3", voice_settings={"voice_profile": "ko-KR-InJoonNeural"})
            gtts.assert_not_called()

    def test_ui_lists_every_catalog_voice_grouped_by_gender(self):
        from pathlib import Path
        from voice_profiles import VOICE_CATALOG

        html = Path("workspace.html").read_text(encoding="utf-8")
        start = html.index('<select id="studio-voice">')
        select = html[start:html.index("</select>", start)]
        self.assertIn('label="한국어 · 남성"', select)
        self.assertIn('label="한국어 · 여성"', select)
        for voice, _, _ in VOICE_CATALOG:
            self.assertIn(f'value="{voice}"', select)


if __name__ == "__main__":
    unittest.main()
