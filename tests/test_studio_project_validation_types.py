import copy
import unittest

from studio_project import ProjectValidationError, validate_project_document


def valid_project():
    return {
        "schema_version": 1,
        "project_id": "project-1",
        "revision": 1,
        "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
        "duration_ms": 10000,
        "tracks": [{"id": "video", "kind": "video", "order": 0, "clips": []}],
        "language_variants": ["ko", "en", "ja"],
    }


class MalformedStudioEnumValidationTests(unittest.TestCase):
    def assert_rejected(self, mutate, expected_error):
        project = valid_project()
        mutate(project)
        with self.assertRaises(ProjectValidationError) as raised:
            validate_project_document(project)
        self.assertEqual(str(raised.exception), expected_error)

    def test_track_kind_array_is_a_validation_error(self):
        self.assert_rejected(
            lambda p: p["tracks"][0].update(kind=[]),
            "unsupported_track_kind",
        )

    def test_audio_language_object_is_a_validation_error(self):
        self.assert_rejected(
            lambda p: p["tracks"][0].update(kind="audio", language={}),
            "unsupported_audio_track_language",
        )

    def test_caption_language_array_is_a_validation_error(self):
        self.assert_rejected(
            lambda p: p["tracks"][0].update(kind="caption", language=[]),
            "unsupported_caption_language",
        )

    def test_render_language_object_is_a_validation_error(self):
        self.assert_rejected(
            lambda p: p.update(render_language={}),
            "unsupported_project_render_language",
        )

    def test_language_variant_object_is_a_validation_error(self):
        self.assert_rejected(
            lambda p: p.update(language_variants=[{}]),
            "unsupported_project_language_variant",
        )


if __name__ == "__main__":
    unittest.main()
