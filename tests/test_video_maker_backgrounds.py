import os
import unittest
from unittest.mock import patch

from PIL import ImageChops

from video_maker import create_cinematic_bg


class VideoMakerBackgroundTests(unittest.TestCase):
    def test_local_backgrounds_are_topic_specific_and_deterministic(self):
        with patch.dict(os.environ, {"NEXUS_ALLOW_PAID_AI": ""}):
            first = create_cinematic_bg("", "technology artificial intelligence")
            same = create_cinematic_bg("", "technology artificial intelligence")
            different = create_cinematic_bg("", "finance markets and money")
        self.assertEqual(first.size, (1200, 2133))
        self.assertIsNone(ImageChops.difference(first, same).getbbox())
        self.assertIsNotNone(ImageChops.difference(first, different).getbbox())

    def test_paid_image_generation_is_disabled_by_default_even_with_a_key(self):
        with patch.dict(os.environ, {"NEXUS_ALLOW_PAID_AI": ""}):
            with patch("video_maker.OpenAI") as openai:
                image = create_cinematic_bg("test-key", "cinematic technology image")
        openai.assert_not_called()
        self.assertEqual(image.size, (1200, 2133))


if __name__ == "__main__":
    unittest.main()
