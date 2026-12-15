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

    def test_project_identifier_rejects_padding_and_embedded_whitespace(self):
        for value in (" project-1", "project-1 ", "project 1", "project\n1", "project\t1"):
            with self.subTest(value=value):
                self.assert_rejected(
                    lambda p, identifier=value: p.update(project_id=identifier),
                    "project_id_must_be_nonempty_string_without_whitespace",
                )

    def test_track_identifier_rejects_control_and_whitespace_characters(self):
        for value in ("video\ntrack", "video\x7ftrack"):
            with self.subTest(value=value):
                self.assert_rejected(
                    lambda p, identifier=value: p["tracks"][0].update(id=identifier),
                    "tracks_0_id_must_be_nonempty_string_without_whitespace",
                )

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

    def test_extreme_clip_source_span_is_rejected_without_float_overflow(self):
        project = valid_project()
        project["tracks"][0]["clips"] = [{
            "id": "clip-1",
            "asset_id": "asset-1",
            "source_in_ms": 0,
            "source_out_ms": 10 ** 1000,
            "timeline_start_ms": 0,
        }]
        with self.assertRaises(ProjectValidationError) as raised:
            validate_project_document(project)
        self.assertEqual(str(raised.exception), "clip_exceeds_project_duration")

    def test_extreme_timeline_start_is_rejected_before_clip_duration_math(self):
        project = valid_project()
        project["tracks"][0]["clips"] = [{
            "id": "clip-1",
            "asset_id": "asset-1",
            "source_in_ms": 0,
            "source_out_ms": 1000,
            "timeline_start_ms": 10 ** 1000,
        }]
        with self.assertRaises(ProjectValidationError) as raised:
            validate_project_document(project)
        self.assertEqual(str(raised.exception), "clip_exceeds_project_duration")


if __name__ == "__main__":
    unittest.main()
