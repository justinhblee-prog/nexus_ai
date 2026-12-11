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
                            {"id": "position-start", "at_ms": 0, "property": "position_x", "value": -70},
                            {"id": "position-end", "at_ms": 1000, "property": "position_x", "value": 70},
                            {"id": "scale-start", "at_ms": 0, "property": "scale_x", "value": 1},
                            {"id": "scale-end", "at_ms": 1000, "property": "scale_x", "value": 1.5},
                            {"id": "opacity-start", "at_ms": 0, "property": "opacity", "value": 1},
                            {"id": "opacity-end", "at_ms": 1000, "property": "opacity", "value": 0.7},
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


if __name__ == "__main__":
    unittest.main()
