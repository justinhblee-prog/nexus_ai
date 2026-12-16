"""Canonical Studio timeline command contract: move, trim, split, delete and validation guards."""
import copy
import unittest

from studio_project import (
    ProjectValidationError,
    apply_timeline_command,
    validate_project_document,
)


def base_project():
    return {
        "schema_version": 1,
        "project_id": "project-1",
        "revision": 1,
        "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
        "duration_ms": 60000,
        "language_variants": ["ko", "en", "ja"],
        "tracks": [
            {
                "id": "video",
                "kind": "video",
                "order": 0,
                "clips": [
                    {
                        "id": "clip-1",
                        "asset_id": "asset-1",
                        "source_in_ms": 1000,
                        "source_out_ms": 5000,
                        "timeline_start_ms": 500,
                        "rate": 1.0,
                    }
                ],
            },
            {"id": "audio", "kind": "audio", "order": 1, "language": "ko", "clips": []},
            {
                "id": "captions",
                "kind": "caption",
                "order": 2,
                "language": "ko",
                "cues": [{"id": "cue-1", "start_ms": 0, "end_ms": 1000, "text": "안녕하세요"}],
            },
        ],
    }


class StudioTimelineCommandTests(unittest.TestCase):
    def command(self, document, **command):
        return apply_timeline_command(document, command)

    def test_move_updates_timeline_start_without_mutating_input(self):
        project = base_project()
        original = copy.deepcopy(project)
        updated = self.command(
            project,
            type="move",
            track_id="video",
            clip_id="clip-1",
            timeline_start_ms=1200,
        )
        self.assertEqual(updated["tracks"][0]["clips"][0]["timeline_start_ms"], 1200)
        self.assertEqual(project, original)
        self.assertEqual(validate_project_document(updated), updated)

    def test_trim_updates_source_bounds_and_keeps_other_clip_fields(self):
        updated = self.command(
            base_project(),
            type="trim",
            track_id="video",
            clip_id="clip-1",
            source_in_ms=2000,
            source_out_ms=4200,
        )
        clip = updated["tracks"][0]["clips"][0]
        self.assertEqual(clip["source_in_ms"], 2000)
        self.assertEqual(clip["source_out_ms"], 4200)
        self.assertEqual(clip["timeline_start_ms"], 500)
        self.assertEqual(clip["asset_id"], "asset-1")

    def test_delete_removes_the_clip(self):
        updated = self.command(base_project(), type="delete", track_id="video", clip_id="clip-1")
        self.assertEqual(updated["tracks"][0]["clips"], [])

    def test_split_creates_second_clip_and_scales_timeline_offset_by_rate(self):
        project = base_project()
        project["tracks"][0]["clips"][0].update({"rate": 2.0, "timeline_start_ms": 500})
        updated = self.command(
            project,
            type="split",
            track_id="video",
            clip_id="clip-1",
            source_at_ms=3000,
            new_clip_id="clip-2",
        )
        clips = updated["tracks"][0]["clips"]
        self.assertEqual([clip["id"] for clip in clips], ["clip-1", "clip-2"])
        left, right = clips
        self.assertEqual((left["source_in_ms"], left["source_out_ms"]), (1000, 3000))
        self.assertEqual((right["source_in_ms"], right["source_out_ms"]), (3000, 5000))
        self.assertEqual(right["timeline_start_ms"], 1500)
        self.assertEqual(right["asset_id"], "asset-1")
        self.assertEqual(right["rate"], 2.0)

    def test_split_preserves_zero_duration_guard_after_second_split(self):
        once = self.command(
            base_project(),
            type="split",
            track_id="video",
            clip_id="clip-1",
            source_at_ms=3000,
            new_clip_id="clip-2",
        )
        twice = self.command(
            once,
            type="split",
            track_id="video",
            clip_id="clip-2",
            source_at_ms=4000,
            new_clip_id="clip-3",
        )
        clips = twice["tracks"][0]["clips"]
        self.assertEqual([clip["id"] for clip in clips], ["clip-1", "clip-2", "clip-3"])
        self.assertEqual(
            [(clip["source_in_ms"], clip["source_out_ms"], clip["timeline_start_ms"]) for clip in clips],
            [(1000, 3000, 500), (3000, 4000, 2500), (4000, 5000, 3500)],
        )

    def test_split_outside_clip_bounds_is_rejected(self):
        for split_at in (1000, 5000, 500, 6000):
            with self.subTest(split_at=split_at):
                with self.assertRaises(ProjectValidationError) as raised:
                    self.command(
                        base_project(),
                        type="split",
                        track_id="video",
                        clip_id="clip-1",
                        source_at_ms=split_at,
                        new_clip_id="clip-2",
                    )
                self.assertEqual(str(raised.exception), "split_point_outside_clip")

    def test_split_rejects_duplicate_or_invalid_new_clip_id(self):
        for new_clip_id, error in (
            ("clip-1", "duplicate_project_element_id"),
            ("", "new_clip_id_must_be_nonempty_string"),
        ):
            with self.subTest(new_clip_id=new_clip_id):
                with self.assertRaises(ProjectValidationError) as raised:
                    self.command(
                        base_project(),
                        type="split",
                        track_id="video",
                        clip_id="clip-1",
                        source_at_ms=3000,
                        new_clip_id=new_clip_id,
                    )
                self.assertEqual(str(raised.exception), error)

    def test_trim_with_non_following_source_bounds_is_rejected(self):
        for bounds in ((3000, 3000), (4000, 3000)):
            with self.subTest(bounds=bounds):
                with self.assertRaises(ProjectValidationError) as raised:
                    self.command(
                        base_project(),
                        type="trim",
                        track_id="video",
                        clip_id="clip-1",
                        source_in_ms=bounds[0],
                        source_out_ms=bounds[1],
                    )
                self.assertEqual(str(raised.exception), "clip_source_out_must_follow_in")

    def test_move_negative_or_past_project_duration_is_rejected(self):
        with self.assertRaises(ProjectValidationError) as negative:
            self.command(
                base_project(),
                type="move",
                track_id="video",
                clip_id="clip-1",
                timeline_start_ms=-1,
            )
        self.assertEqual(str(negative.exception), "timeline_start_ms_must_be_integer_gte_0")
        with self.assertRaises(ProjectValidationError) as overflow:
            self.command(
                base_project(),
                type="move",
                track_id="video",
                clip_id="clip-1",
                timeline_start_ms=60000,
            )
        self.assertEqual(str(overflow.exception), "clip_exceeds_project_duration")

    def test_command_validation_rejects_unknown_targets_and_actions(self):
        cases = (
            (
                {"type": "move", "track_id": "captions", "clip_id": "clip-1", "timeline_start_ms": 0},
                "editable_media_track_not_found",
            ),
            (
                {"type": "move", "track_id": "missing", "clip_id": "clip-1", "timeline_start_ms": 0},
                "editable_media_track_not_found",
            ),
            (
                {"type": "move", "track_id": "video", "clip_id": "missing", "timeline_start_ms": 0},
                "clip_not_found",
            ),
            (
                {"type": "merge", "track_id": "video", "clip_id": "clip-1"},
                "unsupported_timeline_command",
            ),
            (
                {"type": "move", "track_id": "", "clip_id": "clip-1", "timeline_start_ms": 0},
                "track_id_must_be_nonempty_string",
            ),
        )
        for command, error in cases:
            with self.subTest(command=command):
                with self.assertRaises(ProjectValidationError) as raised:
                    apply_timeline_command(base_project(), command)
                self.assertEqual(str(raised.exception), error)

    def test_non_object_command_is_rejected(self):
        for command in (None, [], "move"):
            with self.subTest(command=command):
                with self.assertRaises(ProjectValidationError) as raised:
                    apply_timeline_command(base_project(), command)
                self.assertEqual(str(raised.exception), "timeline_command_must_be_object")


if __name__ == "__main__":
    unittest.main()
