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
    def test_keyframe_frame_compositing_clips_negative_and_outside_positions(self):
        from PIL import Image
        from studio_timeline_renderer import _composite_frame_on_canvas

        canvas = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        frame = Image.new("RGBA", (6, 6), (255, 0, 0, 255))
        _composite_frame_on_canvas(canvas, frame, -3, -2)
        self.assertEqual(canvas.getpixel((0, 0)), (255, 0, 0, 255))
        self.assertEqual(canvas.getpixel((2, 3)), (255, 0, 0, 255))
        self.assertEqual(canvas.getpixel((3, 3)), (0, 0, 0, 0))

        _composite_frame_on_canvas(canvas, frame, 20, 20)
        self.assertEqual(canvas.getpixel((9, 9)), (0, 0, 0, 0))
        canvas.close()
        frame.close()

    def test_visual_keyframes_interpolate_opacity_scale_position_and_rotation(self):
        import numpy as np
        from moviepy import ColorClip
        from studio_timeline_renderer import _apply_visual_keyframes, _keyframe_value

        keyframes = [
            {"id": "o0", "at_ms": 0, "property": "opacity", "value": 0.0},
            {"id": "o1", "at_ms": 1000, "property": "opacity", "value": 1.0},
            {"id": "s0", "at_ms": 0, "property": "scale_x", "value": 1.0},
            {"id": "s1", "at_ms": 1000, "property": "scale_x", "value": 2.0},
            {"id": "p0", "at_ms": 0, "property": "position_x", "value": 0.0},
            {"id": "p1", "at_ms": 1000, "property": "position_x", "value": 40.0},
            {"id": "r0", "at_ms": 0, "property": "rotation", "value": 0.0},
            {"id": "r1", "at_ms": 1000, "property": "rotation", "value": 90.0},
        ]
        self.assertAlmostEqual(_keyframe_value(keyframes, "opacity", 500, 1), 0.5)
        source = ColorClip(size=(100, 100), color=(255, 255, 255), duration=1)
        transformed = _apply_visual_keyframes(source, {"keyframes": keyframes}, 100, 100, 1)
        try:
            mask = transformed.mask.get_frame(0.5)
            self.assertAlmostEqual(float(np.max(mask)), 0.5, delta=0.02)
            self.assertEqual(transformed.get_frame(0.5).shape, (100, 100, 3))
            self.assertGreater(float(np.sum(mask)), 1000)
        finally:
            transformed.close()
            source.close()

    def test_visual_keyframe_render_callback_uses_precomputed_curves(self):
        from unittest.mock import patch
        import numpy as np
        from moviepy import ColorClip
        from studio_timeline_renderer import _apply_visual_keyframes

        keyframes = [
            {"id": f"o{index}", "at_ms": index * 100, "property": "opacity", "value": index / 10}
            for index in range(11)
        ]
        source = ColorClip(size=(32, 32), color=(255, 255, 255), duration=1)
        transformed = _apply_visual_keyframes(source, {"keyframes": keyframes}, 32, 32, 1)
        try:
            # The legacy helper sorts keyframes on every callback. The renderer
            # must now use its one-time prepared curves for both RGB and mask.
            with patch("studio_timeline_renderer._keyframe_value", side_effect=AssertionError("per-frame keyframe sort")):
                self.assertAlmostEqual(float(np.max(transformed.mask.get_frame(0.5))), 0.5, delta=0.02)
                self.assertEqual(transformed.get_frame(0.5).shape, (32, 32, 3))
        finally:
            transformed.close()
            source.close()

    def test_caption_wrapping_respects_pixel_width_for_korean_and_japanese_without_spaces(self):
        from PIL import Image, ImageDraw
        from studio_timeline_renderer import _font, _wrap_caption_lines

        draw = ImageDraw.Draw(Image.new("RGBA", (800, 300), (0, 0, 0, 0)))
        font = _font("ja", 58)
        for language_text in (
            "이것은공백이없는한국어자막문장입니다그리고계속이어집니다이것은공백이없는한국어자막문장입니다그리고계속이어집니다",
            "これは空白のない日本語字幕の文章ですさらに続きますこれは空白のない日本語字幕の文章ですさらに続きます",
        ):
            lines = _wrap_caption_lines(language_text, draw, font, 80, max_lines=5)
            self.assertGreater(len(lines), 1)
            self.assertLessEqual(len(lines), 5)
            for line in lines:
                bounds = draw.textbbox((0, 0), line, font=font, stroke_width=2)
                self.assertLessEqual(bounds[2] - bounds[0], 80)

    def test_caption_overlay_stays_inside_small_portrait_canvas(self):
        import numpy as np
        from studio_timeline_renderer import _caption_overlay

        text = (
            "이것은 작은 세로 화면에서도 아래쪽이 잘리지 않아야 하는 "
            "다섯 줄 이상의 긴 자막 문장입니다. "
            "일본어字幕も含む長いテキストです。"
        )
        overlay = _caption_overlay(text, "ko", 360, 640, 1.0, 0.0)
        self.assertIsNotNone(overlay)
        try:
            frame = overlay.get_frame(0)
            self.assertEqual(frame.shape, (640, 360, 3))
            mask = overlay.mask.get_frame(0)
            visible_rows = np.where(mask.max(axis=1) > 0)[0]
            self.assertGreater(len(visible_rows), 0)
            safe_margin = max(12, round(640 * 0.035))
            self.assertLessEqual(int(visible_rows.max()), 640 - safe_margin - 1)
        finally:
            overlay.close()

    def test_caption_wrapping_preserves_space_delimited_words(self):
        from PIL import Image, ImageDraw
        from studio_timeline_renderer import _font, _wrap_caption_lines

        draw = ImageDraw.Draw(Image.new("RGBA", (800, 300), (0, 0, 0, 0)))
        text = "NEXUS captions preserve complete English words"
        lines = _wrap_caption_lines(text, draw, _font("en", 58), 420, max_lines=5)
        self.assertGreater(len(lines), 1)
        self.assertEqual(" ".join(lines), text)
        for line in lines:
            bounds = draw.textbbox((0, 0), line, font=_font("en", 58), stroke_width=2)
            self.assertLessEqual(bounds[2] - bounds[0], 420)

    def test_font_selection_normalizes_underscore_locale_tags(self):
        from unittest.mock import patch
        from studio_timeline_renderer import _font

        with (
            patch("studio_timeline_renderer.glob.glob", return_value=["/fonts/NotoSansCJK.ttc"]) as paths,
            patch("PIL.ImageFont.truetype", return_value=object()),
        ):
            _font("ja_JP", 24)
        self.assertTrue(any("NotoSansCJK" in call.args[0] for call in paths.call_args_list))

    def test_regional_language_tags_match_base_render_language(self):
        source = Path(__file__).resolve().parents[1] / "studio_timeline_renderer.py"
        code = source.read_text(encoding="utf-8")
        self.assertIn('str(track.get("language")).replace("_", "-").split("-")[0].lower() != target_audio_language', code)
        self.assertIn('str(language).replace("_", "-").split("-")[0].lower() != target_caption_language', code)
        self.assertIn('str(caption_language or project.get("render_language") or "ko").replace("_", "-").split("-")[0].lower()', code)

    def test_timeline_render_falls_back_to_only_saved_caption_language(self):
        from unittest.mock import patch
        from studio_timeline_renderer import _caption_overlay

        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "source.png"
            output_path = Path(directory) / "fallback.mp4"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)
            project = {
                "schema_version": 1, "project_id": "caption-fallback", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 1000,
                "tracks": [
                    {"id": "image-track", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "english-captions", "kind": "caption", "language": "en",
                     "cues": [{"id": "cue-1", "start_ms": 0, "end_ms": 900, "text": "English fallback"}]},
                ],
            }
            with patch("studio_timeline_renderer._caption_overlay", wraps=_caption_overlay) as overlay_factory:
                render_studio_timeline(
                    project, {"image-asset": str(image_path)}, str(output_path),
                    caption_language="ko-KR",
                )
            self.assertEqual(overlay_factory.call_count, 1)
            self.assertEqual(overlay_factory.call_args.args[1], "en")
            self.assertTrue(output_path.is_file())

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



    def test_saved_captions_overlay_existing_generated_video_without_changing_duration(self):
        import numpy as np
        from moviepy import AudioClip, ColorClip, VideoFileClip
        from studio_timeline_renderer import overlay_studio_captions

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "generated.mp4"
            audio = AudioClip(
                lambda t: 0.05 * np.sin(2 * np.pi * 440 * t), duration=1.2, fps=22050
            )
            base = ColorClip(size=(360, 640), color=(30, 90, 150), duration=1.2).with_audio(audio)
            base.write_videofile(
                str(output), fps=12, codec="libx264", audio_codec="aac", logger=None
            )
            base.close()
            audio.close()
            project = {
                "render_language": "ko",
                "tracks": [{
                    "id": "ko-captions", "kind": "caption", "language": "ko",
                    "cues": [{"id": "cue-1", "start_ms": 100, "end_ms": 1000, "text": "자막 오버레이"}],
                }],
            }
            self.assertEqual(overlay_studio_captions(str(output), project, "ko-KR"), str(output))
            rendered = VideoFileClip(str(output))
            try:
                self.assertAlmostEqual(rendered.duration, 1.2, delta=0.15)
                self.assertEqual((int(rendered.w), int(rendered.h)), (360, 640))
                self.assertIsNotNone(rendered.audio)
            finally:
                rendered.close()


    def test_caption_overlay_uses_the_only_saved_language_when_default_locale_differs(self):
        from moviepy import ColorClip
        from studio_timeline_renderer import overlay_studio_captions

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "generated.mp4"
            base = ColorClip(size=(360, 640), color=(30, 90, 150), duration=1.0)
            base.write_videofile(str(output), fps=12, codec="libx264", audio=False, logger=None)
            base.close()
            project = {
                "tracks": [{
                    "id": "en-captions", "kind": "caption", "language": "en",
                    "cues": [{"id": "cue-1", "start_ms": 0, "end_ms": 900, "text": "English captions"}],
                }],
            }
            # Korean is the workspace default, but the project only contains English cues.
            self.assertEqual(overlay_studio_captions(str(output), project, "ko-KR"), str(output))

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
                "duration_ms": 2000, "language_variants": ["en", "ja"], "render_language": "en",
                "tracks": [
                    {"id": "image-track", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "en-dub", "kind": "audio", "language": "en-US", "order": 1, "clips": [{
                        "id": "en-clip", "asset_id": "en-asset",
                        "source_in_ms": 0, "source_out_ms": 1000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "ja-dub", "kind": "audio", "language": "ja-JP", "order": 2, "clips": [{
                        "id": "ja-clip", "asset_id": "ja-asset",
                        "source_in_ms": 0, "source_out_ms": 2000,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                ],
            }
            assets = {"image-asset": str(image_path), "en-asset": str(en_path), "ja-asset": str(ja_path)}
            for locale, expected in (("en-US", 1.0), ("ja-JP", 2.0), ("fr-FR", 1.0)):
                output = Path(directory) / f"locale-{locale}.mp4"
                render_studio_timeline(project, assets, str(output), caption_language=locale)
                rendered = VideoFileClip(str(output))
                try:
                    self.assertAlmostEqual(rendered.duration, expected, delta=0.15)
                finally:
                    rendered.close()

    def test_renderer_defaults_to_saved_render_language_without_explicit_override(self):
        from moviepy import VideoFileClip

        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "source.png"
            en_path = Path(directory) / "en.wav"
            ja_path = Path(directory) / "ja.wav"
            output = Path(directory) / "saved-language-default.mp4"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)
            sample_rate = 22050
            for path, seconds in ((en_path, 1), (ja_path, 2)):
                with wave.open(str(path), "wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(sample_rate)
                    audio.writeframes(b"\x00\x00" * sample_rate * seconds)
            project = {
                "schema_version": 1, "project_id": "saved-render-language", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 2000, "language_variants": ["en", "ja"], "render_language": "en",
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
                    {"id": "en-captions", "kind": "caption", "language": "en",
                     "cues": [{"id": "en-cue", "start_ms": 0, "end_ms": 800, "text": "English"}]},
                    {"id": "ja-captions", "kind": "caption", "language": "ja",
                     "cues": [{"id": "ja-cue", "start_ms": 0, "end_ms": 1800, "text": "日本語"}]},
                ],
            }
            render_studio_timeline(
                project,
                {"image-asset": str(image_path), "en-asset": str(en_path), "ja-asset": str(ja_path)},
                str(output),
            )
            rendered = VideoFileClip(str(output))
            try:
                self.assertAlmostEqual(rendered.duration, 1.0, delta=0.15)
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




    def test_caption_overlay_normalizes_underscore_locale_for_language_selection(self):
        from unittest.mock import patch
        from moviepy import ColorClip
        from studio_timeline_renderer import overlay_studio_captions, _caption_overlay
    
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "generated.mp4"
            base = ColorClip(size=(360, 640), color=(30, 90, 150), duration=1.0)
            base.write_videofile(str(output), fps=12, codec="libx264", audio=False, logger=None)
            base.close()
            project = {"tracks": [
                {"id": "ko", "kind": "caption", "language": "ko",
                 "cues": [{"id": "ko-1", "start_ms": 0, "end_ms": 800, "text": "한국어"}]},
                {"id": "ja", "kind": "caption", "language": "ja_JP",
                 "cues": [{"id": "ja-1", "start_ms": 0, "end_ms": 800, "text": "日本語"}]},
            ]}
            with patch("studio_timeline_renderer._caption_overlay", wraps=_caption_overlay) as factory:
                overlay_studio_captions(str(output), project, "ja_JP")
            self.assertEqual(factory.call_count, 1)
            self.assertEqual(factory.call_args.args[1], "ja")
    

    def test_generated_voice_is_mixed_with_timeline_audio_track(self):
        import numpy as np
        from moviepy import VideoFileClip

        with tempfile.TemporaryDirectory() as directory:
            image_path = Path(directory) / "source.png"
            music_path = Path(directory) / "music.wav"
            voice_path = Path(directory) / "voice.wav"
            output_path = Path(directory) / "voice-and-music.mp4"
            Image.new("RGB", (360, 640), (30, 90, 150)).save(image_path)

            sample_rate = 22050
            def write_tone(path, frequency, duration, amplitude=0.15):
                samples = np.arange(round(sample_rate * duration), dtype=np.float64) / sample_rate
                signal = np.sin(2 * np.pi * frequency * samples) * amplitude
                pcm = np.clip(signal * 32767, -32768, 32767).astype("<i2")
                with wave.open(str(path), "wb") as audio:
                    audio.setnchannels(1)
                    audio.setsampwidth(2)
                    audio.setframerate(sample_rate)
                    audio.writeframes(pcm.tobytes())

            write_tone(music_path, 880, 1.2)
            write_tone(voice_path, 440, 1.4)
            project = {
                "schema_version": 1, "project_id": "voice-mix-test", "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 1200,
                "tracks": [
                    {"id": "image-track", "kind": "image", "order": 0, "clips": [{
                        "id": "image-clip", "asset_id": "image-asset",
                        "source_in_ms": 0, "source_out_ms": 1200,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                    {"id": "music-track", "kind": "audio", "order": 1, "clips": [{
                        "id": "music-clip", "asset_id": "music-asset",
                        "source_in_ms": 0, "source_out_ms": 1200,
                        "timeline_start_ms": 0, "rate": 1.0,
                    }]},
                ],
            }
            render_studio_timeline(
                project,
                {"image-asset": str(image_path), "music-asset": str(music_path)},
                str(output_path),
                voice_audio_path=str(voice_path),
            )

            rendered = VideoFileClip(str(output_path))
            try:
                self.assertIsNotNone(rendered.audio)
                self.assertAlmostEqual(rendered.duration, 1.4, delta=0.18)
                # MoviePy decodes the AAC output at its native rate. Sampling
                # below that rate through AudioFileClip can alias the signal to
                # near-zero; analyze at the decoded rate instead.
                analysis_rate = int(rendered.audio.fps or sample_rate)
                audio = rendered.audio.to_soundarray(fps=analysis_rate)
                channels = [audio[:, index] for index in range(audio.shape[1])] if audio.ndim > 1 else [audio]
                start, end = round(analysis_rate * 0.2), round(analysis_rate * 1.0)
                frequencies = np.fft.rfftfreq(end - start, d=1 / analysis_rate)

                def tone_energy(target):
                    band = (frequencies >= target - 12) & (frequencies <= target + 12)
                    energies = []
                    for channel in channels:
                        segment = channel[start:end]
                        spectrum = np.abs(np.fft.rfft(segment * np.hanning(len(segment))))
                        energies.append(float(spectrum[band].max()))
                    return max(energies, default=0.0)

                self.assertGreater(tone_energy(880), 10, "timeline music tone is missing from rendered audio")
                self.assertGreater(tone_energy(440), 10, "generated voice tone is missing from rendered audio")
            finally:
                rendered.close()


if __name__ == "__main__":
    unittest.main()