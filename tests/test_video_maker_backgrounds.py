import pathlib
import unittest

from PIL import ImageChops

from procedural_visuals import create_procedural_background


class VideoMakerBackgroundTests(unittest.TestCase):
    def test_local_backgrounds_are_topic_specific_and_deterministic(self):
        first = create_procedural_background("technology artificial intelligence")
        same = create_procedural_background("technology artificial intelligence")
        different = create_procedural_background("finance markets and money")
        self.assertEqual(first.size, (1200, 2133))
        self.assertIsNone(ImageChops.difference(first, same).getbbox())
        self.assertIsNotNone(ImageChops.difference(first, different).getbbox())

    def test_paid_image_generation_requires_explicit_opt_in(self):
        source = pathlib.Path("video_maker.py").read_text(encoding="utf-8")
        self.assertIn('os.getenv("NEXUS_ALLOW_PAID_AI", "").strip().lower() == "true"', source)
        env_example = pathlib.Path(".env.example").read_text(encoding="utf-8")
        self.assertIn("NEXUS_ALLOW_PAID_AI=false", env_example)



if __name__ == "__main__":
    unittest.main()
