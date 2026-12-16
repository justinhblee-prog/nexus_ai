import os
import tempfile
import unittest
from unittest.mock import Mock, patch

from hosted_worker import RenderQualityError, _safe_render_failure_code, voice_settings_for_locale, process_one_job


JOB = {
    "job_id": "22222222-2222-4222-8222-222222222222",
    "workspace_id": "wsp_11111111-1111-4111-8111-111111111111",
    "lease_token": "lease-token",
    "topic": "AI creator workflow",
    "title": "",
    "script": "",
    "channel_name": "NEXUS Channel",
    "persona": "전문가 톤",
}


class HostedWorkerTests(unittest.TestCase):

    def test_platform_variant_voice_settings_follow_target_locale(self):
        base = {"voice_profile": "ko-KR-InJoonNeural", "caption_language": "ko-KR", "voice_rate": 8}
        english = voice_settings_for_locale(base, "en-GB")
        japanese = voice_settings_for_locale(base, "ja-JP")
        korean = voice_settings_for_locale(base, "ko-KR")
        self.assertEqual(english["voice_profile"], "en-US-JennyNeural")
        self.assertEqual(english["caption_language"], "en-US")
        self.assertEqual(japanese["voice_profile"], "ja-JP-NanamiNeural")
        self.assertEqual(japanese["caption_language"], "ja-JP")
        self.assertEqual(korean["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(english["voice_rate"], 8)
        self.assertEqual(base["voice_profile"], "ko-KR-InJoonNeural")

    def test_saved_studio_timeline_assets_are_downloaded_and_passed_to_renderer(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.list_job_platform_variants.return_value = []
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.get_job_studio_project.return_value = {
            "schema_version": 1, "project_id": "project-1", "revision": 1,
            "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
            "duration_ms": 5000,
            "tracks": [{"id": "video-1", "kind": "video", "order": 0, "clips": [{
                "id": "clip-1", "asset_id": "asset-video-1",
                "source_in_ms": 0, "source_out_ms": 5000,
                "timeline_start_ms": 0, "rate": 1.0,
            }]}],
        }
        admin.get_studio_asset.return_value = {
            "asset_id": "asset-video-1", "media_type": "video/mp4",
            "content": b"private-source-video",
        }
        admin.create_asset.return_value = [{"asset_id": "rendered-asset"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            output_path = handle.name
        captured = {}
        def renderer(*args, **kwargs):
            captured.update(kwargs)
            source_path = kwargs["project_assets"]["asset-video-1"]
            with open(source_path, "rb") as source:
                self.assertEqual(source.read(), b"private-source-video")
            return output_path, "Timeline title", "Timeline script"
        try:
            self.assertTrue(process_one_job(
                admin, "worker-test", renderer=renderer,
                validator=Mock(return_value={"ok": True, "errors": []}),
            ))
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)
        self.assertIn("project_document", captured)
        self.assertIn("project_assets", captured)
        admin.get_studio_asset.assert_called_once_with("asset-video-1", JOB["workspace_id"], JOB["job_id"])


    def test_caption_only_studio_project_is_passed_to_renderer_without_asset_downloads(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.list_job_platform_variants.return_value = []
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.get_job_studio_project.return_value = {
            "schema_version": 1, "project_id": "caption-only", "revision": 1,
            "profile": {"width": 1080, "height": 1920, "fps_num": 30, "fps_den": 1},
            "duration_ms": 3000,
            "tracks": [{
                "id": "ko-captions", "kind": "caption", "language": "ko", "order": 0,
                "cues": [{"id": "cue-1", "start_ms": 0, "end_ms": 2000, "text": "자막 테스트"}],
            }],
        }
        admin.create_asset.return_value = [{"asset_id": "rendered-asset"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            output_path = handle.name
        renderer = Mock(return_value=(output_path, "Caption title", "Caption script"))
        try:
            self.assertTrue(process_one_job(
                admin, "worker-test", renderer=renderer,
                validator=Mock(return_value={"ok": True, "errors": []}),
            ))
        finally:
            if os.path.exists(output_path):
                os.remove(output_path)
        self.assertIn("project_document", renderer.call_args.kwargs)
        self.assertEqual(renderer.call_args.kwargs["project_document"]["project_id"], "caption-only")
        self.assertEqual(renderer.call_args.kwargs["project_assets"], {})
        admin.get_studio_asset.assert_not_called()

    def test_successful_render_uses_free_fallback_and_stops_for_human_review(self):
        admin = Mock()
        admin.list_job_platform_variants.return_value = []
        admin.claim_next_shorts_job.return_value = JOB
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.return_value = [{"asset_id": "asset-1"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "Generated title", "Generated script"))
        validator = Mock(return_value={"ok": True, "errors": []})
        try:
            processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator)
        finally:
            if os.path.exists(path):
                os.remove(path)
        self.assertTrue(processed)
        self.assertEqual(renderer.call_args.kwargs["openai_key"], "")
        admin.upload_storage_object.assert_called_once()
        admin.create_asset.assert_called_once()
        admin.finish_shorts_job.assert_called_once()
        finish_args, finish_kwargs = admin.finish_shorts_job.call_args
        self.assertTrue(finish_args[2])
        self.assertTrue(finish_kwargs["output_storage_key"].startswith(JOB["workspace_id"] + "/"))
        self.assertEqual(finish_kwargs["title"], "Generated title")

    def test_studio_settings_are_loaded_and_passed_to_renderer(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = {**JOB, "script": "첫 문장. 둘째 문장. 셋째 문장. 넷째 문장."}
        admin.get_job_studio_settings.return_value = {
            "voice_profile": "ko-KR-InJoonNeural", "voice_rate": 8,
            "voice_pitch": -2, "caption_style": "minimal", "scene_plan": ["opening"]
        }
        admin.list_job_platform_variants.return_value = []
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.return_value = [{"asset_id": "asset-1"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "Edited title", "Edited script"))
        try:
            self.assertTrue(process_one_job(admin, "worker-test", renderer=renderer, validator=Mock(return_value={"ok": True, "errors": []})))
        finally:
            if os.path.exists(path):
                os.remove(path)
        admin.get_job_studio_settings.assert_called_once_with(JOB["job_id"], JOB["workspace_id"])
        self.assertEqual(renderer.call_args.kwargs["voice_settings"]["voice_profile"], "ko-KR-InJoonNeural")
        self.assertEqual(renderer.call_args.kwargs["scene_plan"], ["opening"])
        self.assertEqual(renderer.call_args.kwargs["caption_style"], "minimal")

    def test_ambiguous_finish_response_preserves_media_and_asset(self):
        admin = Mock()
        admin.list_job_platform_variants.return_value = []
        admin.claim_next_shorts_job.return_value = JOB
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.return_value = [{"asset_id": "asset-1"}]

        def commit_then_lose_response(*args, **kwargs):
            # Simulate the database committing review_pending before the HTTP
            # response is lost in transit.
            admin.committed_output_key = kwargs["output_storage_key"]
            raise TimeoutError("response lost after commit")

        admin.finish_shorts_job.side_effect = commit_then_lose_response
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "Generated title", "Generated script"))
        validator = Mock(return_value={"ok": True, "errors": []})
        try:
            processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator)
        finally:
            if os.path.exists(path):
                os.remove(path)

        self.assertTrue(processed)
        self.assertTrue(admin.committed_output_key.startswith(JOB["workspace_id"] + "/"))
        admin.delete_asset.assert_not_called()
        admin.delete_storage_object.assert_not_called()
        self.assertEqual(admin.finish_shorts_job.call_count, 1)

    def test_heartbeat_interval_scales_down_for_short_worker_leases(self):
        from hosted_worker import _heartbeat_loop

        class StopAfterOneHeartbeat:
            def __init__(self):
                self.waits = 0
                self.wait_seconds = []

            def wait(self, seconds):
                self.waits += 1
                self.wait_seconds.append(seconds)
                return self.waits > 1

        admin = Mock()
        admin.heartbeat_shorts_job.return_value = True
        stop = StopAfterOneHeartbeat()
        lost = __import__("threading").Event()

        _heartbeat_loop(admin, JOB["job_id"], JOB["lease_token"], stop, lost, 6)

        self.assertEqual(stop.waits, 2)
        self.assertEqual(stop.wait_seconds, [2.0, 2.0])
        admin.heartbeat_shorts_job.assert_called_once_with(JOB["job_id"], JOB["lease_token"], 6)
        self.assertFalse(lost.is_set())

        short_admin = Mock()
        short_admin.heartbeat_shorts_job.return_value = True
        short_stop = StopAfterOneHeartbeat()
        _heartbeat_loop(short_admin, JOB["job_id"], JOB["lease_token"], short_stop, __import__("threading").Event(), 1)
        self.assertEqual(len(short_stop.wait_seconds), 2)
        self.assertAlmostEqual(short_stop.wait_seconds[0], 1 / 3, places=6)
        self.assertAlmostEqual(short_stop.wait_seconds[1], 1 / 3, places=6)
        short_admin.heartbeat_shorts_job.assert_called_once_with(JOB["job_id"], JOB["lease_token"], 1)

    def test_no_available_jobs_does_not_start_renderer(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = None
        renderer = Mock()
        self.assertFalse(process_one_job(admin, "worker-test", renderer=renderer))
        renderer.assert_not_called()

    def test_quality_failure_is_reported_and_never_uploaded(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "Title", "Script"))
        validator = Mock(return_value={"ok": False, "errors": ["h264_video"]})
        try:
            processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator)
        finally:
            if os.path.exists(path):
                os.remove(path)
        self.assertTrue(processed)
        admin.upload_storage_object.assert_not_called()
        admin.finish_shorts_job.assert_called_once()
        self.assertFalse(admin.finish_shorts_job.call_args.args[2])
        self.assertEqual(admin.finish_shorts_job.call_args.kwargs["error"], "h264_video")

    def test_successful_qa_records_a_safe_summary_without_blocking_render(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.list_job_platform_variants.return_value = []
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.return_value = [{"asset_id": "asset-1"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "Generated title", "Generated script"))
        validator = Mock(return_value={
            "ok": True, "errors": [],
            "checks": {"h264_video": True, "aac_audio": True, "vertical": True},
        })
        try:
            self.assertTrue(process_one_job(admin, "worker-test", renderer=renderer, validator=validator))
        finally:
            if os.path.exists(path):
                os.remove(path)
        self.assertEqual(
            [call.args[2] for call in admin.create_job_event.call_args_list],
            ["render.started", "render.phase", "render.phase", "render.qa_passed", "render.phase"],
        )
        self.assertEqual(admin.create_job_event.call_args_list[3].args[3], {
            "qa_status": "passed", "qa_passed_count": 3,
            "qa_failed_count": 0, "qa_error_codes": [],
        })
        admin.finish_shorts_job.assert_called_once()

    def test_failed_qa_records_safe_error_codes_and_never_uploads(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "Title", "Script"))
        validator = Mock(return_value={
            "ok": False, "errors": ["h264_video", "audio_stream_missing"],
            "checks": {"h264_video": False, "aac_audio": False},
        })
        try:
            self.assertTrue(process_one_job(admin, "worker-test", renderer=renderer, validator=validator))
        finally:
            if os.path.exists(path):
                os.remove(path)
        self.assertEqual(
            [call.args[2] for call in admin.create_job_event.call_args_list],
            ["render.started", "render.phase", "render.phase", "render.qa_failed"],
        )
        self.assertEqual(admin.create_job_event.call_args_list[-1].args[3], {
            "qa_status": "failed", "qa_passed_count": 0, "qa_failed_count": 2,
            "qa_error_codes": ["h264_video", "audio_stream_missing"],
        })
        admin.upload_storage_object.assert_not_called()

    def test_qa_event_persistence_failure_does_not_fail_a_valid_render(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.list_job_platform_variants.return_value = []
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.return_value = [{"asset_id": "asset-1"}]
        admin.finish_shorts_job.return_value = "review_pending"
        admin.create_job_event.side_effect = RuntimeError("event persistence unavailable")
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "Generated title", "Generated script"))
        validator = Mock(return_value={"ok": True, "errors": [], "checks": {"h264_video": True}})
        try:
            self.assertTrue(process_one_job(admin, "worker-test", renderer=renderer, validator=validator))
        finally:
            if os.path.exists(path):
                os.remove(path)
        admin.upload_storage_object.assert_called_once()
        admin.finish_shorts_job.assert_called_once_with(
            JOB["job_id"], JOB["lease_token"], True,
            output_storage_key=admin.finish_shorts_job.call_args.kwargs["output_storage_key"],
            title="Generated title", script="Generated script", max_attempts=3,
        )

    def test_quality_failure_codes_are_safe_and_arbitrary_exception_text_is_hidden(self):
        self.assertEqual(_safe_render_failure_code(RenderQualityError("h264_video,missing_audio")), "h264_video,missing_audio")
        self.assertEqual(_safe_render_failure_code(RenderQualityError("Bearer secret-token")), "render_quality_failed")
        self.assertEqual(_safe_render_failure_code(RuntimeError("access_token=secret")), "RuntimeError")

    def test_worker_lease_loss_prevents_media_upload(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.heartbeat_shorts_job.return_value = False
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"x" * 2048)
            path = handle.name
        renderer = Mock(return_value=(path, "Title", "Script"))
        validator = Mock(return_value={"ok": True, "errors": []})
        try:
            processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator, lease_seconds=60)
        finally:
            if os.path.exists(path):
                os.remove(path)
        self.assertTrue(processed)
        admin.upload_storage_object.assert_not_called()


    def test_platform_variant_is_rendered_qa_checked_and_saved_for_review(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.list_job_platform_variants.return_value = [{
            "variant_id": "55555555-5555-4555-8555-555555555555",
            "platform_id": "youtube",
            "locale": "en-US",
            "metadata": {"output_role": "original"},
        }]
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.side_effect = [
            [{"asset_id": "master-asset"}],
            [{"asset_id": "variant-asset"}],
        ]
        admin.update_job_platform_variant.return_value = [{"variant_id": "variant-1"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"m" * 2048)
            master_path = handle.name
        renderer = Mock(return_value=(master_path, "Generated title", "Generated script"))
        validator = Mock(return_value={
            "ok": True, "errors": [], "checks": {"platform_dimensions": True},
            "metadata": {"width": 1080, "height": 1920},
        })

        def render_variant(_source, output, platform_id):
            with open(output, "wb") as handle:
                handle.write(b"v" * 2048)
            return {
                "platform_id": platform_id, "width": 1080, "height": 1920,
                "video_codec": "h264", "audio_codec": "aac",
            }

        try:
            with patch.dict(os.environ, {"NEXUS_OLLAMA_BASE_URL": ""}), patch("platform_adaptation.render_platform_variant", side_effect=render_variant):
                processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator)
        finally:
            if os.path.exists(master_path):
                os.remove(master_path)
        self.assertTrue(processed)
        self.assertEqual(admin.upload_storage_object.call_count, 2)
        self.assertEqual(admin.create_asset.call_count, 2)
        update_payload = admin.update_job_platform_variant.call_args.args[3]
        self.assertEqual(update_payload["status"], "review_pending")
        self.assertEqual(update_payload["asset_id"], "variant-asset")
        self.assertEqual(update_payload["metadata"]["width"], 1080)
        self.assertEqual(update_payload["metadata"]["content"]["title"], "Generated title")
        self.assertEqual(update_payload["metadata"]["content"]["description"], "Generated script")
        self.assertEqual(update_payload["metadata"]["content"]["requested_locale"], "en-US")
        self.assertEqual(update_payload["metadata"]["content"]["localization_status"], "translation_unavailable_source_preserved")
        self.assertTrue(update_payload["metadata"]["requires_human_review"])
        self.assertEqual(admin.finish_shorts_job.call_args.args[2], True)

    def test_cross_platform_variant_requires_local_creative_rewrite_and_renders_new_script(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.list_job_platform_variants.return_value = [{
            "variant_id": "55555555-5555-4555-8555-555555555555",
            "platform_id": "tiktok",
            "locale": "ko-KR",
            "metadata": {"output_role": "adaptation"},
        }]
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.side_effect = [
            [{"asset_id": "master-asset"}],
            [{"asset_id": "variant-asset"}],
        ]
        admin.update_job_platform_variant.return_value = [{"variant_id": "variant-1"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"m" * 2048)
            master_path = handle.name
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"a" * 2048)
            adapted_path = handle.name
        renderer = Mock(side_effect=[
            (master_path, "Master title", "M" * 220),
            (adapted_path, "Adapted title", "A" * 220),
        ])
        validator = Mock(return_value={
            "ok": True, "errors": [], "checks": {"platform_dimensions": True},
            "metadata": {"width": 1080, "height": 1920},
        })
        adaptation = {
            "title": "Adapted title",
            "hook": "A new hook for TikTok",
            "script": "A" * 220,
            "cta": "Save this for later",
            "transformation_summary": "New hook, faster pacing, and a distinct ending.",
            "platform_id": "tiktok",
            "target_locale": "ko-KR",
            "source_script_sha256": "a" * 64,
            "transformation_type": "creative_rewrite_hook_pacing_structure",
            "requires_human_review": True,
        }

        def render_variant(source, output, platform_id):
            self.assertEqual(source, adapted_path)
            with open(output, "wb") as handle:
                handle.write(b"v" * 2048)
            return {
                "platform_id": platform_id, "width": 1080, "height": 1920,
                "video_codec": "h264", "audio_codec": "aac",
            }

        try:
            with patch("local_ollama.adapt_short_content_for_platform", return_value=adaptation) as adapt:
                with patch("platform_adaptation.render_platform_variant", side_effect=render_variant):
                    processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator)
        finally:
            for path in (master_path, adapted_path):
                if os.path.exists(path):
                    os.remove(path)
        self.assertTrue(processed)
        adapt.assert_called_once()
        self.assertEqual(renderer.call_count, 2)
        self.assertEqual(renderer.call_args.kwargs["script_override"], "A" * 220)
        metadata = admin.update_job_platform_variant.call_args.args[3]["metadata"]
        self.assertEqual(metadata["creative_adaptation"]["transformation_type"], "creative_rewrite_hook_pacing_structure")
        self.assertTrue(metadata["lineage"]["is_creatively_distinct"])
        self.assertEqual(metadata["content"]["title"], "Adapted title")

    def test_failed_platform_variant_is_isolated_from_master_review(self):
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.list_job_platform_variants.return_value = [{
            "variant_id": "55555555-5555-4555-8555-555555555555",
            "platform_id": "tiktok",
            "metadata": {"output_role": "original"},
        }]
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.return_value = [{"asset_id": "master-asset"}]
        admin.update_job_platform_variant.return_value = [{"variant_id": "variant-1"}]
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"m" * 2048)
            master_path = handle.name
        renderer = Mock(return_value=(master_path, "Generated title", "Generated script"))
        validator = Mock(return_value={"ok": True, "errors": []})
        try:
            with patch("platform_adaptation.render_platform_variant", side_effect=RuntimeError("ffmpeg failed")):
                processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator)
        finally:
            if os.path.exists(master_path):
                os.remove(master_path)
        self.assertTrue(processed)
        self.assertEqual(admin.update_job_platform_variant.call_args.args[3]["status"], "failed")
        self.assertEqual(admin.finish_shorts_job.call_args.args[2], True)
        admin.upload_storage_object.assert_called_once()
        admin.create_asset.assert_called_once()

    def test_uncertain_variant_persistence_is_never_downgraded_to_failed(self):
        """A lost response must not overwrite a derivative that may already be review_pending."""
        admin = Mock()
        admin.claim_next_shorts_job.return_value = JOB
        admin.list_job_platform_variants.return_value = [{
            "variant_id": "66666666-6666-4666-8666-666666666666",
            "platform_id": "youtube",
            "metadata": {"output_role": "original"},
        }]
        admin.get_job_creator.return_value = "11111111-1111-4111-8111-111111111111"
        admin.create_asset.return_value = [{"asset_id": "master-asset"}]
        # The review_pending PATCH fails after the request may already have committed.
        admin.update_job_platform_variant.side_effect = TimeoutError("transport timeout")
        admin.finish_shorts_job.return_value = "review_pending"
        with tempfile.NamedTemporaryFile(delete=False, suffix=".mp4") as handle:
            handle.write(b"m" * 2048)
            master_path = handle.name
        renderer = Mock(return_value=(master_path, "Generated title", "Generated script"))
        validator = Mock(return_value={
            "ok": True, "errors": [], "metadata": {"width": 1080, "height": 1920},
        })
        try:
            def render_variant(source_path, output_path, platform_id):
                with open(output_path, "wb") as handle:
                    handle.write(b"v" * 2048)
                return {
                    "platform_id": platform_id, "width": 1080, "height": 1920,
                    "video_codec": "h264", "audio_codec": "aac",
                }
            with patch("platform_adaptation.render_platform_variant", side_effect=render_variant):
                processed = process_one_job(admin, "worker-test", renderer=renderer, validator=validator)
        finally:
            if os.path.exists(master_path):
                os.remove(master_path)
        self.assertTrue(processed)
        # Exactly one PATCH attempt: never a follow-up write that would replace
        # review_pending with failed.
        self.assertEqual(admin.update_job_platform_variant.call_count, 1)
        self.assertEqual(admin.update_job_platform_variant.call_args.args[3]["status"], "review_pending")
        # The rendered media and asset stay for the human review / reconciliation path.
        admin.delete_asset.assert_not_called()
        admin.delete_storage_object.assert_not_called()
        self.assertEqual(admin.finish_shorts_job.call_args.args[2], True)

if __name__ == "__main__":
    unittest.main()
