import unittest

from studio_project import (
    ProjectValidationError,
    apply_timeline_command,
    validate_project_document,
)


def sample_project():
    return {
        "schema_version": 1,
        "project_id": "project-1",
        "revision": 1,
        "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
        "duration_ms": 12000,
        "tracks": [
            {
                "id": "video-1", "kind": "video", "order": 0,
                "clips": [{
                    "id": "clip-1", "asset_id": "workspace-asset-1",
                    "source_in_ms": 1000, "source_out_ms": 6000,
                    "timeline_start_ms": 0, "rate": 1.0,
                }],
            },
            {
                "id": "caption-ko", "kind": "caption", "language": "ko",
                "order": 1,
                "cues": [{"id": "cue-1", "start_ms": 100, "end_ms": 900, "text": "안녕하세요"}],
            },
        ],
        "language_variants": ["ko", "en", "ja"],
    }


class StudioProjectContractTests(unittest.TestCase):
    def test_valid_project_is_returned_as_detached_copy(self):
        original = sample_project()
        normalized = validate_project_document(original)
        normalized["tracks"][0]["clips"][0]["timeline_start_ms"] = 250
        self.assertEqual(original["tracks"][0]["clips"][0]["timeline_start_ms"], 0)

    def test_rejects_non_integer_time(self):
        project = sample_project()
        project["tracks"][0]["clips"][0]["source_in_ms"] = 1.5
        with self.assertRaisesRegex(ProjectValidationError, "source_in_ms_must_be_integer"):
            validate_project_document(project)

    def test_rejects_duplicate_element_ids(self):
        project = sample_project()
        project["tracks"][1]["cues"][0]["id"] = "clip-1"
        with self.assertRaisesRegex(ProjectValidationError, "duplicate_project_element_id"):
            validate_project_document(project)

    def test_rejects_clip_outside_project_duration(self):
        project = sample_project()
        project["tracks"][0]["clips"][0]["timeline_start_ms"] = 9000
        with self.assertRaisesRegex(ProjectValidationError, "clip_exceeds_project_duration"):
            validate_project_document(project)

    def test_move_command_does_not_mutate_input(self):
        original = sample_project()
        updated = apply_timeline_command(original, {
            "type": "move", "track_id": "video-1", "clip_id": "clip-1",
            "timeline_start_ms": 500,
        })
        self.assertEqual(updated["tracks"][0]["clips"][0]["timeline_start_ms"], 500)
        self.assertEqual(original["tracks"][0]["clips"][0]["timeline_start_ms"], 0)

    def test_split_preserves_source_and_timeline_continuity(self):
        updated = apply_timeline_command(sample_project(), {
            "type": "split", "track_id": "video-1", "clip_id": "clip-1",
            "source_at_ms": 3000, "new_clip_id": "clip-2",
        })
        left, right = updated["tracks"][0]["clips"]
        self.assertEqual((left["source_in_ms"], left["source_out_ms"]), (1000, 3000))
        self.assertEqual((right["source_in_ms"], right["source_out_ms"]), (3000, 6000))
        self.assertEqual(right["timeline_start_ms"], 2000)

    def test_rejects_split_outside_clip(self):
        with self.assertRaisesRegex(ProjectValidationError, "split_point_outside_clip"):
            apply_timeline_command(sample_project(), {
                "type": "split", "track_id": "video-1", "clip_id": "clip-1",
                "source_at_ms": 1000, "new_clip_id": "clip-2",
            })

    def test_accepts_and_validates_explicit_render_language(self):
        project = sample_project()
        project["render_language"] = "ja"
        self.assertEqual(validate_project_document(project)["render_language"], "ja")
        project["render_language"] = "fr"
        with self.assertRaisesRegex(ProjectValidationError, "unsupported_project_render_language"):
            validate_project_document(project)

    def test_rejects_unsupported_audio_track_language(self):
        project = sample_project()
        project["tracks"].append({
            "id": "audio-en", "kind": "audio", "language": "fr", "order": 2, "clips": [],
        })
        with self.assertRaisesRegex(ProjectValidationError, "unsupported_audio_track_language"):
            validate_project_document(project)

    def test_rejects_unsafe_frame_dimensions(self):
        project = sample_project()
        project["profile"]["width"] = 100000
        with self.assertRaisesRegex(ProjectValidationError, "project_frame_dimensions_exceed_limit"):
            validate_project_document(project)

    def test_rejects_excessive_frame_rate(self):
        project = sample_project()
        project["profile"]["fps_num"] = 240
        with self.assertRaisesRegex(ProjectValidationError, "project_frame_rate_exceeds_limit"):
            validate_project_document(project)

    def test_rejects_excessive_project_duration(self):
        project = sample_project()
        project["duration_ms"] = 600001
        with self.assertRaisesRegex(ProjectValidationError, "project_duration_exceeds_limit"):
            validate_project_document(project)

    def test_rejects_too_many_media_clips(self):
        project = sample_project()
        project["tracks"][0]["clips"] = [
            {
                "id": f"clip-{index}", "asset_id": "workspace-asset-1",
                "source_in_ms": 0, "source_out_ms": 1000,
                "timeline_start_ms": 0, "rate": 1.0,
            }
            for index in range(129)
        ]
        with self.assertRaisesRegex(ProjectValidationError, "too_many_media_clips"):
            validate_project_document(project)

    def test_rejects_too_many_caption_cues(self):
        project = sample_project()
        project["tracks"][1]["cues"] = [
            {"id": f"cue-{index}", "start_ms": 0, "end_ms": 1, "text": "cue"}
            for index in range(3001)
        ]
        with self.assertRaisesRegex(ProjectValidationError, "too_many_caption_cues"):
            validate_project_document(project)

    def test_clip_fade_transitions_are_bounded_and_fit_clip(self):
        project = sample_project()
        clip = project["tracks"][0]["clips"][0]
        clip["transition_in_ms"] = 1500
        clip["transition_out_ms"] = 1500
        self.assertEqual(validate_project_document(project)["tracks"][0]["clips"][0]["transition_in_ms"], 1500)
        clip["transition_in_ms"] = 5001
        with self.assertRaisesRegex(ProjectValidationError, "clip_transition_exceeds_limit"):
            validate_project_document(project)
        clip["transition_in_ms"] = 3000
        clip["transition_out_ms"] = 2500
        with self.assertRaisesRegex(ProjectValidationError, "clip_transitions_exceed_clip_duration"):
            validate_project_document(project)

    def test_transition_command_updates_clip_fades(self):
        updated = apply_timeline_command(sample_project(), {
            "type": "transition", "track_id": "video-1", "clip_id": "clip-1",
            "transition_in_ms": 500, "transition_out_ms": 750,
        })
        clip = updated["tracks"][0]["clips"][0]
        self.assertEqual(clip["transition_in_ms"], 500)
        self.assertEqual(clip["transition_out_ms"], 750)

    def test_split_preserves_outer_fades_without_duplicating_inner_fades(self):
        project = sample_project()
        clip = project["tracks"][0]["clips"][0]
        clip["transition_in_ms"] = 500
        clip["transition_out_ms"] = 600
        updated = apply_timeline_command(project, {
            "type": "split", "track_id": "video-1", "clip_id": "clip-1",
            "source_at_ms": 3000, "new_clip_id": "clip-2",
        })
        left, right = updated["tracks"][0]["clips"]
        self.assertEqual((left["transition_in_ms"], left["transition_out_ms"]), (500, 0))
        self.assertEqual((right["transition_in_ms"], right["transition_out_ms"]), (0, 600))

    def test_delete_command(self):
        updated = apply_timeline_command(sample_project(), {
            "type": "delete", "track_id": "video-1", "clip_id": "clip-1",
        })
        self.assertEqual(updated["tracks"][0]["clips"], [])


if __name__ == "__main__":
    unittest.main()
