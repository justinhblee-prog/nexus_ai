import unittest

from studio_project import ProjectValidationError, apply_timeline_command, validate_project_document


def project():
    return {
        "schema_version": 1,
        "project_id": "project-1",
        "revision": 1,
        "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
        "duration_ms": 10000,
        "language_variants": ["ko"],
        "tracks": [{
            "id": "video-track",
            "kind": "video",
            "order": 0,
            "clips": [{
                "id": "clip-1",
                "asset_id": "asset-1",
                "source_in_ms": 0,
                "source_out_ms": 5000,
                "timeline_start_ms": 0,
                "rate": 1.0,
                "keyframes": [],
            }],
        }],
    }


class StudioKeyframeContractTests(unittest.TestCase):
    def test_valid_keyframes_are_preserved_and_normalized(self):
        document = project()
        document["tracks"][0]["clips"][0]["keyframes"] = [
            {"id": "kf-1", "at_ms": 100, "property": "opacity", "value": 0.5},
            {"id": "kf-2", "at_ms": 4000, "property": "position_x", "value": -120},
        ]
        result = validate_project_document(document)
        self.assertEqual(result["tracks"][0]["clips"][0]["keyframes"], document["tracks"][0]["clips"][0]["keyframes"])

    def test_keyframe_command_upserts_and_sorts(self):
        result = apply_timeline_command(project(), {
            "type": "keyframe_upsert", "track_id": "video-track", "clip_id": "clip-1",
            "keyframe_id": "kf-late", "at_ms": 900, "property": "opacity", "value": 1,
        })
        result = apply_timeline_command(result, {
            "type": "keyframe_upsert", "track_id": "video-track", "clip_id": "clip-1",
            "keyframe_id": "kf-early", "at_ms": 100, "property": "opacity", "value": 0,
        })
        frames = result["tracks"][0]["clips"][0]["keyframes"]
        self.assertEqual([frame["id"] for frame in frames], ["kf-early", "kf-late"])

    def test_keyframe_command_updates_existing_identity(self):
        document = project()
        document["tracks"][0]["clips"][0]["keyframes"] = [
            {"id": "kf-1", "at_ms": 100, "property": "opacity", "value": 0.5}
        ]
        result = apply_timeline_command(document, {
            "type": "keyframe_upsert", "track_id": "video-track", "clip_id": "clip-1",
            "keyframe_id": "kf-1", "at_ms": 200, "property": "opacity", "value": 1,
        })
        self.assertEqual(len(result["tracks"][0]["clips"][0]["keyframes"]), 1)
        self.assertEqual(result["tracks"][0]["clips"][0]["keyframes"][0]["at_ms"], 200)

    def test_keyframe_delete_is_scoped_to_target_clip(self):
        document = project()
        document["tracks"][0]["clips"][0]["keyframes"] = [
            {"id": "kf-1", "at_ms": 100, "property": "opacity", "value": 0.5}
        ]
        result = apply_timeline_command(document, {
            "type": "keyframe_delete", "track_id": "video-track", "clip_id": "clip-1",
            "keyframe_id": "kf-1",
        })
        self.assertEqual(result["tracks"][0]["clips"][0]["keyframes"], [])

    def test_invalid_property_and_out_of_clip_time_are_rejected(self):
        for frame in (
            {"id": "kf-1", "at_ms": 10, "property": "filter_sql", "value": 1},
            {"id": "kf-1", "at_ms": 5001, "property": "opacity", "value": 1},
        ):
            document = project()
            document["tracks"][0]["clips"][0]["keyframes"] = [frame]
            with self.subTest(frame=frame), self.assertRaises(ProjectValidationError):
                validate_project_document(document)

    def test_split_partitions_clip_local_keyframes_without_duplicate_ids(self):
        document = project()
        document["tracks"][0]["clips"][0]["keyframes"] = [
            {"id": "kf-left", "at_ms": 1000, "property": "opacity", "value": 0.5},
            {"id": "kf-right", "at_ms": 3000, "property": "opacity", "value": 1},
        ]
        result = apply_timeline_command(document, {
            "type": "split", "track_id": "video-track", "clip_id": "clip-1",
            "source_at_ms": 2000, "new_clip_id": "clip-2",
        })
        left, right = result["tracks"][0]["clips"]
        self.assertEqual([item["id"] for item in left["keyframes"]], ["kf-left"])
        self.assertEqual(right["keyframes"], [
            {"id": "kf-right", "at_ms": 1000, "property": "opacity", "value": 1}
        ])

    def test_keyframe_controls_are_wired_to_revision_checked_commands(self):
        from pathlib import Path
        workspace = Path("workspace.html").read_text(encoding="utf-8")
        for marker in (
            "data-keyframe-property", "data-keyframe-at", "data-keyframe-value",
            "data-keyframe-add", "data-keyframe-delete",
            "studio-media-bin-search", "data-bin-preview", "data-bin-insert",
            "data-bin-delete", "refreshStudioMediaBin",
            "type:'keyframe_upsert'", "type:'keyframe_delete'",
            "renderStudioCues();void refreshStudioMediaBin();syncStudioHistoryControls()",
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker, workspace)

    def test_non_finite_values_and_duplicate_ids_are_rejected(self):
        document = project()
        document["tracks"][0]["clips"][0]["keyframes"] = [
            {"id": "kf-nan", "at_ms": 10, "property": "opacity", "value": float("nan")}
        ]
        with self.assertRaises(ProjectValidationError):
            validate_project_document(document)

        document = project()
        document["tracks"][0]["clips"][0]["keyframes"] = [
            {"id": "kf-duplicate", "at_ms": 10, "property": "opacity", "value": 0.5},
            {"id": "kf-duplicate", "at_ms": 20, "property": "scale_x", "value": 1.5},
        ]
        with self.assertRaises(ProjectValidationError):
            validate_project_document(document)

    def test_duplicate_keyframe_property_at_same_timestamp_is_rejected(self):
        document = project()
        document["tracks"][0]["clips"][0]["keyframes"] = [
            {"id": "kf-a", "at_ms": 100, "property": "opacity", "value": 0.25},
            {"id": "kf-b", "at_ms": 100, "property": "opacity", "value": 0.75},
        ]
        with self.assertRaisesRegex(ProjectValidationError, "duplicate_keyframe_property_timestamp"):
            validate_project_document(document)

        with self.assertRaisesRegex(ProjectValidationError, "duplicate_keyframe_property_timestamp"):
            apply_timeline_command(document, {
                "type": "keyframe_upsert", "track_id": "video-track", "clip_id": "clip-1",
                "keyframe_id": "kf-b", "at_ms": 100, "property": "opacity", "value": 0.9,
            })

    def test_keyframe_values_respect_property_specific_render_ranges(self):
        invalid_frames = (
            {"id": "kf-opacity-low", "at_ms": 10, "property": "opacity", "value": -0.01},
            {"id": "kf-opacity-high", "at_ms": 10, "property": "opacity", "value": 1.01},
            {"id": "kf-scale-low", "at_ms": 10, "property": "scale_x", "value": 0},
            {"id": "kf-scale-high", "at_ms": 10, "property": "scale_y", "value": 20.01},
            {"id": "kf-rotation", "at_ms": 10, "property": "rotation", "value": 36001},
        )
        for frame in invalid_frames:
            document = project()
            document["tracks"][0]["clips"][0]["keyframes"] = [frame]
            with self.subTest(frame=frame), self.assertRaises(ProjectValidationError):
                validate_project_document(document)

        for prop, value in (("opacity", 0.5), ("scale_x", 20), ("scale_y", 0.01),
                            ("position_x", -100000), ("position_y", 100000),
                            ("rotation", -36000)):
            with self.subTest(prop=prop, value=value):
                result = apply_timeline_command(project(), {
                    "type": "keyframe_upsert", "track_id": "video-track", "clip_id": "clip-1",
                    "keyframe_id": f"kf-{prop}", "at_ms": 100, "property": prop, "value": value,
                })
                self.assertEqual(result["tracks"][0]["clips"][0]["keyframes"][0]["value"], value)

    def test_keyframe_commands_reject_out_of_clip_time_and_unsupported_properties(self):
        for command in (
            {"type": "keyframe_upsert", "keyframe_id": "kf-1", "at_ms": 5001, "property": "opacity", "value": 1},
            {"type": "keyframe_upsert", "keyframe_id": "kf-2", "at_ms": 100, "property": "shader_code", "value": 1},
        ):
            with self.subTest(command=command), self.assertRaises(ProjectValidationError):
                apply_timeline_command(project(), {
                    **command, "track_id": "video-track", "clip_id": "clip-1",
                })


if __name__ == "__main__":
    unittest.main()
