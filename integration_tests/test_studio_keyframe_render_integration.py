"""Production-image integration coverage for Studio timeline keyframe rendering."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image
from moviepy import VideoFileClip

from studio_timeline_renderer import render_studio_timeline


class StudioKeyframeRenderIntegrationTests(unittest.TestCase):
    def test_keyframe_position_is_applied_to_actual_mp4_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "white-square.png"
            output = root / "keyframed.mp4"
            Image.new("RGB", (120, 120), (255, 255, 255)).save(source)
            project = {
                "schema_version": 1,
                "project_id": "keyframe-render-integration",
                "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 1000,
                "language_variants": ["en"],
                "tracks": [{
                    "id": "video-track",
                    "kind": "image",
                    "order": 0,
                    "clips": [{
                        "id": "clip-1",
                        "asset_id": "image-1",
                        "source_in_ms": 0,
                        "source_out_ms": 1000,
                        "timeline_start_ms": 0,
                        "rate": 1.0,
                        "keyframes": [
                            {"id": "position-start", "at_ms": 0, "property": "position_x", "value": -120},
                            {"id": "position-end", "at_ms": 1000, "property": "position_x", "value": 120},
                        ],
                    }],
                }],
            }
            render_studio_timeline(project, {"image-1": str(source)}, str(output))
            rendered = VideoFileClip(str(output))
            try:
                first = rendered.get_frame(0.1)
                last = rendered.get_frame(0.85)

                def bright_pixel_center(frame):
                    ys, xs = np.where(np.mean(frame, axis=2) > 100)
                    self.assertGreater(len(xs), 100)
                    return float(xs.mean())

                first_center = bright_pixel_center(first)
                last_center = bright_pixel_center(last)
                self.assertGreater(last_center - first_center, 60)
                self.assertAlmostEqual(rendered.duration, 1.0, delta=0.15)
            finally:
                rendered.close()


    def test_scale_opacity_rotation_and_vertical_position_are_applied_to_mp4_frames(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "white-square.png"
            output = root / "all-keyframes.mp4"
            Image.new("RGB", (120, 120), (255, 255, 255)).save(source)
            project = {
                "schema_version": 1,
                "project_id": "keyframe-all-properties-integration",
                "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 1000,
                "language_variants": ["en"],
                "tracks": [{
                    "id": "video-track",
                    "kind": "image",
                    "order": 0,
                    "clips": [{
                        "id": "clip-1",
                        "asset_id": "image-1",
                        "source_in_ms": 0,
                        "source_out_ms": 1000,
                        "timeline_start_ms": 0,
                        "rate": 1.0,
                        "keyframes": [
                            {"id": "sx-start", "at_ms": 0, "property": "scale_x", "value": 0.5},
                            {"id": "sx-end", "at_ms": 1000, "property": "scale_x", "value": 1.0},
                            {"id": "sy-start", "at_ms": 0, "property": "scale_y", "value": 0.5},
                            {"id": "sy-end", "at_ms": 1000, "property": "scale_y", "value": 1.0},
                            {"id": "opacity-start", "at_ms": 0, "property": "opacity", "value": 0.2},
                            {"id": "opacity-end", "at_ms": 1000, "property": "opacity", "value": 1.0},
                            {"id": "y-start", "at_ms": 0, "property": "position_y", "value": -100},
                            {"id": "y-end", "at_ms": 1000, "property": "position_y", "value": 100},
                            {"id": "rotation-start", "at_ms": 0, "property": "rotation", "value": 0},
                            {"id": "rotation-end", "at_ms": 1000, "property": "rotation", "value": 90},
                        ],
                    }],
                }],
            }
            render_studio_timeline(project, {"image-1": str(source)}, str(output))
            rendered = VideoFileClip(str(output))
            try:
                first = rendered.get_frame(0.1)
                last = rendered.get_frame(0.85)
                first_bright = np.mean(first, axis=2) > 70
                last_bright = np.mean(last, axis=2) > 70
                self.assertGreater(int(last_bright.sum()), int(first_bright.sum()) * 1.5)
                self.assertGreater(float(last.mean()), float(first.mean()) + 15)
                first_y, first_x = np.where(first_bright)
                last_y, last_x = np.where(last_bright)
                self.assertGreater(float(last_y.mean()), float(first_y.mean()) + 80)
                self.assertGreater(float(last_x.max() - last_x.min()), float(first_x.max() - first_x.min()) * 1.2)
                self.assertAlmostEqual(rendered.duration, 1.0, delta=0.15)
            finally:
                rendered.close()


    def test_rotation_keyframe_changes_encoded_mp4_geometry(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "white-square.png"
            output = root / "rotation.mp4"
            Image.new("RGB", (120, 120), (255, 255, 255)).save(source)
            project = {
                "schema_version": 1,
                "project_id": "keyframe-rotation-integration",
                "revision": 1,
                "profile": {"width": 360, "height": 640, "fps_num": 12, "fps_den": 1},
                "duration_ms": 1000,
                "language_variants": ["en"],
                "tracks": [{
                    "id": "video-track",
                    "kind": "image",
                    "order": 0,
                    "clips": [{
                        "id": "clip-1",
                        "asset_id": "image-1",
                        "source_in_ms": 0,
                        "source_out_ms": 1000,
                        "timeline_start_ms": 0,
                        "rate": 1.0,
                        "keyframes": [
                            {"id": "rotation-start", "at_ms": 0, "property": "rotation", "value": 0},
                            {"id": "rotation-end", "at_ms": 1000, "property": "rotation", "value": 90},
                        ],
                    }],
                }],
            }
            render_studio_timeline(project, {"image-1": str(source)}, str(output))
            rendered = VideoFileClip(str(output))
            try:
                first = rendered.get_frame(0.1)
                last = rendered.get_frame(0.85)
                first_y = np.where(np.mean(first, axis=2) > 100)[0]
                last_y = np.where(np.mean(last, axis=2) > 100)[0]
                self.assertGreater(len(first_y), 100)
                self.assertGreater(len(last_y), 100)
                self.assertLess(int(last_y.max() - last_y.min()), int(first_y.max() - first_y.min()) * 0.85)
            finally:
                rendered.close()


if __name__ == "__main__":
    unittest.main()
