import importlib.util
import tempfile
import unittest
import wave
from pathlib import Path

from PIL import Image

from studio_timeline_renderer import render_studio_timeline


@unittest.skipUnless(
    importlib.util.find_spec('moviepy') and importlib.util.find_spec('numpy') and importlib.util.find_spec('PIL'),
    'optional media rendering dependencies are installed in the production runtime image',
)
class StudioTimelineRendererTests(unittest.TestCase):
    def test_renders_image_audio_and_timed_caption_into_mp4(self):
        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "source.png"
            audio_path = Path(directory) / "voice.wav"
            output_path = Path(directory) / "timeline.mp4"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)
            sample_rate = 22050
            with wave.open(str(audio_path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(sample_rate)
                audio.writeframes(b"\x00\x00" * sample_rate)
            project = {
                "schema_version": 1, "project_id": "render-test", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 1000, "language_variants": ["en", "ja"],
                "tracks": [
                    {"id": "image-track", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                        "transition_in_ms": 150, "transition_out_ms": 150,
                        "keyframes": [
                            {"time_ms": 0, "scale": 1.0, "x": 0.5, "y": 0.5},
                            {"time_ms": 1000, "scale": 1.12, "x": 0.4, "y": 0.6},
                        ],
                    }]},
                    {"id": "audio-track", "kind": "audio", "order": 1, "clips": [{
                        "id": "audio-clip", "asset_id": "audio-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                        "transition_in_ms": 100, "transition_out_ms": 100,
                    }]},
                    {"id": "caption-track", "kind": "caption", "order": 2, "language": "en",
                     "cues": [{"id": "cue-1", "start_ms": 0, "end_ms": 900, "text": "NEXUS timeline"}]},
                    {"id": "caption-ja", "kind": "caption", "order": 3, "language": "ja",
                     "cues": [{"id": "cue-ja", "start_ms": 100, "end_ms": 850, "text": "日本語の字幕"}]},
                ],
            }
            render_studio_timeline(
                project,
                {"image-asset": str(image_path), "audio-asset": str(audio_path)},
                str(output_path),
            )
            self.assertTrue(output_path.is_file())
            self.assertGreater(output_path.stat().st_size, 1024)
            japanese_path = Path(directory) / "timeline-ja.mp4"
            render_studio_timeline(
                project,
                {"image-asset": str(image_path), "audio-asset": str(audio_path)},
                str(japanese_path),
                caption_language="ja",
            )
            self.assertTrue(japanese_path.is_file())
            self.assertGreater(japanese_path.stat().st_size, 1024)


    def test_renderer_selects_audio_track_for_requested_locale(self):
        from moviepy import VideoFileClip

        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "source.png"
            en_path = Path(directory) / "en.wav"
            ja_path = Path(directory) / "ja.wav"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)
            sample_rate = 22050
            for path, seconds in ((en_path, 1), (ja_path, 2)):
                with wave.open(str(path), "wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(sample_rate)
                    audio.writeframes(b"\x00\x00" * sample_rate * seconds)
            project = {
                "schema_version": 1, "project_id": "locale-dub-test", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 2000, "language_variants": ["en", "ja"],
                "tracks": [
                    {"id": "image-track", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "en-dub", "kind": "audio", "language": "en", "order": 1, "clips": [{
                        "id": "en-clip", "asset_id": "en-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "ja-dub", "kind": "audio", "language": "ja", "order": 2, "clips": [{
                        "id": "ja-clip", "asset_id": "ja-asset",
                        "source_in_ms": 0, "source_out_ms": 2000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                ],
            }
            assets = {"image-asset": str(image_path), "en-asset": str(en_path), "ja-asset": str(ja_path)}
            for locale, expected in (("en", 1.0), ("ja", 2.0)):
                output = Path(directory) / f"locale-{locale}.mp4"
                render_studio_timeline(project, assets, str(output), caption_language=locale)
                rendered = VideoFileClip(str(output))
                try:
                    self.assertAlmostEqual(rendered.duration, expected, delta=0.15)
                finally:
                    rendered.close()

    def test_saved_render_language_selects_matching_dub_and_captions(self):
        from moviepy import VideoFileClip

        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "source.png"
            en_path = Path(directory) / "en.wav"
            ja_path = Path(directory) / "ja.wav"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)
            sample_rate = 22050
            for path, seconds in ((en_path, 1), (ja_path, 2)):
                with wave.open(str(path), "wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(sample_rate)
                    audio.writeframes(b"\\x00\\x00" * sample_rate * seconds)
            project = {
                "schema_version": 1, "project_id": "saved-locale-test", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 2000, "render_language": "ja-JP",
                "tracks": [
                    {"id": "image", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "en-audio", "kind": "audio", "language": "en", "order": 1, "clips": [{
                        "id": "en-clip", "asset_id": "en",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "ja-audio", "kind": "audio", "language": "ja", "order": 2, "clips": [{
                        "id": "ja-clip", "asset_id": "ja",
                        "source_in_ms": 0, "source_out_ms": 2000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "en-caption", "kind": "caption", "language": "en-US", "order": 3,
                     "cues": [{"id": "en-cue", "start_ms": 0, "end_ms": 900, "text": "English"}]},
                    {"id": "ja-caption", "kind": "caption", "language": "ja-JP", "order": 4,
                     "cues": [{"id": "ja-cue", "start_ms": 0, "end_ms": 900, "text": "日本語"}]},
                ],
            }
            output = Path(directory) / "saved-ja.mp4"
            render_studio_timeline(
                project, {"image": str(image_path), "en": str(en_path), "ja": str(ja_path)},
                str(output),
            )
            rendered = VideoFileClip(str(output))
            try:
                self.assertAlmostEqual(rendered.duration, 2.0, delta=0.15)
            finally:
                rendered.close()

    def test_multiple_localized_dubs_require_an_explicit_render_locale(self):
        project = {
            "schema_version": 1, "project_id": "ambiguous-locale-test", "revision": 1,
            "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
            "duration_ms": 1000,
            "tracks": [
                {"id": "en", "kind": "audio", "language": "en", "clips": [{
                    "id": "en-clip", "asset_id": "en", "source_in_ms": 0,
                    "source_out_ms": 1000, "timeline_start_ms": 0, "rate": 1.0,
                }]},
                {"id": "ja", "kind": "audio", "language": "ja", "clips": [{
                    "id": "ja-clip", "asset_id": "ja", "source_in_ms": 0,
                    "source_out_ms": 1000, "timeline_start_ms": 0, "rate": 1.0,
                }]},
            ],
        }
        with self.assertRaisesRegex(ValueError, "studio_timeline_render_language_required"):
            render_studio_timeline(project, {}, "unused.mp4")

    def test_voiceover_is_mixed_with_explicit_audio_and_extends_caption_tail(self):
        from moviepy import VideoFileClip

        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "source.png"
            music_path = Path(directory) / "music.wav"
            voice_path = Path(directory) / "voice.wav"
            output_path = Path(directory) / "mixed.mp4"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)
            sample_rate = 22050
            for path, seconds in ((music_path, 1), (voice_path, 2)):
                with wave.open(str(path), "wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(sample_rate)
                    audio.writeframes(b"\x00\x00" * sample_rate * seconds)
            project = {
                "schema_version": 1, "project_id": "voice-mix-test", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 1000, "language_variants": ["en"],
                "tracks": [
                    {"id": "image-track", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "music-track", "kind": "audio", "order": 1, "clips": [{
                        "id": "music-clip", "asset_id": "music-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "caption-track", "kind": "caption", "order": 2, "language": "en",
                     "cues": [{"id": "cue-tail", "start_ms": 1000, "end_ms": 1800, "text": "Caption tail"}]},
                ],
            }
            render_studio_timeline(
                project,
                {"image-asset": str(image_path), "music-asset": str(music_path)},
                str(output_path),
                voice_audio_path=str(voice_path),
                caption_language="en",
            )
            rendered = VideoFileClip(str(output_path))
            try:
                self.assertGreaterEqual(rendered.duration, 1.9)
                self.assertIsNotNone(rendered.audio)
                self.assertGreaterEqual(rendered.audio.duration, 1.9)
            finally:
                rendered.close()


if __name__ == "__main__":
    unittest.main()
