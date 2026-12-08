import importlib.util
import os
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
                    }]},
                    {"id": "audio-track", "kind": "audio", "order": 1, "clips": [{
                        "id": "audio-clip", "asset_id": "audio-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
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


    def test_rejects_audio_source_interval_beyond_asset_duration(self):
        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "source.png"
            audio_path = Path(directory) / "short.wav"
            output_path = Path(directory) / "invalid.mp4"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)
            sample_rate = 22050
            with wave.open(str(audio_path), "wb") as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(sample_rate)
                audio.writeframes(b"\x00\x00" * sample_rate)
            project = {
                "schema_version": 1, "project_id": "source-bound-test", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 2000, "language_variants": ["en"],
                "tracks": [
                    {"id": "image-track", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "audio-track", "kind": "audio", "order": 1, "clips": [{
                        "id": "audio-clip", "asset_id": "audio-asset",
                        "source_in_ms": 0, "source_out_ms": 2000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                ],
            }
            with self.assertRaisesRegex(ValueError, "studio_timeline_source_interval_exceeds_asset"):
                render_studio_timeline(
                    project,
                    {"image-asset": str(image_path), "audio-asset": str(audio_path)},
                    str(output_path),
                )


    def test_rejects_video_source_interval_beyond_asset_duration(self):
        from moviepy import ColorClip

        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "background.png"
            video_path = Path(directory) / "short.mp4"
            output_path = Path(directory) / "invalid-video.mp4"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)
            source = ColorClip(size=(360, 640), color=(180, 40, 40), duration=1)
            try:
                source.write_videofile(
                    str(video_path), fps=12, codec="libx264", audio=False, logger=None
                )
            finally:
                source.close()
            project = {
                "schema_version": 1, "project_id": "video-source-bound-test", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 2000, "language_variants": ["en"],
                "tracks": [
                    {"id": "image-track", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "video-track", "kind": "video", "order": 1, "clips": [{
                        "id": "video-clip", "asset_id": "video-asset",
                        "source_in_ms": 0, "source_out_ms": 2000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                ],
            }
            with self.assertRaisesRegex(ValueError, "studio_timeline_source_interval_exceeds_asset"):
                render_studio_timeline(
                    project,
                    {"image-asset": str(image_path), "video-asset": str(video_path)},
                    str(output_path),
                )


if __name__ == "__main__":
    unittest.main()
