import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run-content-batch.py"
SPEC = importlib.util.spec_from_file_location("nexus_content_batch", SCRIPT)
batch = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(batch)


class ContentBatchTests(unittest.TestCase):
    def test_preflight_defaults_to_the_same_model_as_script_generation(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps({
            "models": [{"name": "qwen2.5-coder:7b"}]
        }).encode("utf-8")
        with patch.dict(os.environ, {}, clear=True), \
             patch.object(batch, "urlopen", return_value=response) as open_tags, \
             patch.object(batch.shutil, "which", return_value="ffprobe"):
            result = batch.preflight_local_runtime()
        self.assertEqual(result["ollama_model"], "qwen2.5-coder:7b")
        open_tags.assert_called_once_with("http://127.0.0.1:11434/api/tags", timeout=5)

    def test_cli_accepts_a_separate_output_directory_for_new_batches(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(sys, "argv", [
                "run-content-batch.py", "--execute", "--allow-cloud-tts",
                "--output-dir", tmp,
            ]), patch.dict(os.environ, {
                "NEXUS_ALLOW_PAID_OPENAI": "0",
                "NEXUS_ALLOW_PAID_IMAGE_API": "0",
            }), patch.object(batch, "preflight_local_runtime", return_value={"ollama_model": "test"}), \
                 patch.object(batch, "run_batch", return_value=0) as run:
                result = batch.main()
        self.assertEqual(result, 0)
        run.assert_called_once_with(13, 17, output_dir=tmp, resume=False)

    def test_checkpoint_schema_supports_work_item_ids_above_legacy_limits(self):
        destination = Path("/tmp/nexus-checkpoint-large")
        checkpoint = {
            "schema_version": 1,
            "output_dir": str(destination),
            "target": {"originals": 101, "platform_variants": 205},
            "records": [],
            "masters": [{
                "id": f"original-{index:06d}",
                "title": f"Title {index}",
                "sentences": ["one", "two", "three", "four"],
            } for index in range(1, 102)],
            "seen_fingerprints": [],
        }
        self.assertTrue(batch._validate_checkpoint_payload(
            checkpoint, destination, 101, 205
        ))

    def test_checkpoint_schema_rejects_wrong_container_and_malformed_master(self):
        destination = Path("/tmp/nexus-checkpoint-test")
        valid = {
            "schema_version": 1,
            "output_dir": str(destination),
            "target": {"originals": 13, "platform_variants": 17},
            "records": [],
            "masters": [{
                "id": "original-01", "title": "Title",
                "sentences": ["a", "b", "c", "d"],
            }],
            "seen_fingerprints": ["a" * 64],
        }
        self.assertTrue(batch._validate_checkpoint_payload(valid, destination, 13, 17))
        self.assertFalse(batch._validate_checkpoint_payload([], destination, 13, 17))
        malformed = dict(valid)
        malformed["masters"] = [{"id": "original-01", "title": "Title", "sentences": ["only one"]}]
        self.assertFalse(batch._validate_checkpoint_payload(malformed, destination, 13, 17))
        malformed = dict(valid)
        malformed["seen_fingerprints"] = ["not-a-digest"]
        self.assertFalse(batch._validate_checkpoint_payload(malformed, destination, 13, 17))

    def test_checkpoint_schema_rejects_duplicate_and_malformed_work_records(self):
        destination = Path("/tmp/nexus-checkpoint-records")
        script_digest = "b" * 64
        artifact_digest = "a" * 64
        valid = {
            "schema_version": 1,
            "output_dir": str(destination),
            "target": {"originals": 13, "platform_variants": 17},
            "masters": [{
                "id": "original-01", "title": "Master title",
                "sentences": ["one", "two", "three", "four"],
            }],
            "seen_fingerprints": [script_digest],
            "records": [{
                "id": "original-01", "kind": "original", "parent_id": None,
                "platform": None, "ok": True, "video_path": "/tmp/master.mp4",
                "script_sha256": script_digest,
                "qa": {"metadata": {"sha256": artifact_digest}},
            }],
        }
        self.assertTrue(batch._validate_checkpoint_payload(valid, destination, 13, 17))

        duplicate_record = dict(valid)
        duplicate_record["records"] = valid["records"] * 2
        self.assertFalse(batch._validate_checkpoint_payload(duplicate_record, destination, 13, 17))

        duplicate_master = dict(valid)
        duplicate_master["masters"] = valid["masters"] * 2
        self.assertFalse(batch._validate_checkpoint_payload(duplicate_master, destination, 13, 17))

        missing_artifact_fingerprint = dict(valid)
        missing_artifact_fingerprint["records"] = [
            {**valid["records"][0], "qa": {"metadata": {}}}
        ]
        self.assertFalse(batch._validate_checkpoint_payload(missing_artifact_fingerprint, destination, 13, 17))

        unknown_platform = dict(valid)
        unknown_platform["records"] = [{
            "id": "variant-01", "kind": "platform_variant", "parent_id": "original-01",
            "platform": "Unknown Platform", "ok": False,
        }]
        self.assertFalse(batch._validate_checkpoint_payload(unknown_platform, destination, 13, 17))

        orphaned_original = dict(valid)
        orphaned_original["masters"] = []
        self.assertFalse(batch._validate_checkpoint_payload(orphaned_original, destination, 13, 17))

        missing_variant_parent = dict(valid)
        missing_variant_parent["records"] = [{
            "id": "variant-01", "kind": "platform_variant", "parent_id": None,
            "platform": batch.PLATFORMS[0], "ok": False, "failed_stage": "local_ollama_adaptation",
        }]
        self.assertFalse(batch._validate_checkpoint_payload(missing_variant_parent, destination, 13, 17))

        parent_generation_failure = dict(valid)
        parent_generation_failure["records"] = [{
            "id": "variant-01", "kind": "platform_variant", "parent_id": None,
            "platform": batch.PLATFORMS[0], "ok": False, "failed_stage": "parent_generation",
        }]
        self.assertTrue(batch._validate_checkpoint_payload(parent_generation_failure, destination, 13, 17))

    def test_checkpoint_reuse_rejects_duplicate_video_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = Path(tmp) / "one.mp4"
            artifact.write_bytes(b"verified video artifact")
            digest = __import__("hashlib").sha256(artifact.read_bytes()).hexdigest()
            first = {
                "id": "original-01", "ok": True, "video_path": str(artifact),
                "qa": {"metadata": {"sha256": digest}},
            }
            duplicate = {
                "id": "original-02", "ok": True, "video_path": str(artifact),
                "qa": {"metadata": {"sha256": digest}},
            }
            reused = set()
            with patch.object(batch, "validate_video", return_value={
                "ok": True, "metadata": {"sha256": digest}, "errors": [],
            }) as validate:
                first["script_text"] = "기존 체크포인트의 문장입니다."
                self.assertIsNotNone(batch._reuse_checkpoint_record(first, reused))
                self.assertEqual(first["factuality_review"]["unverified_claim_count"], 1)
                self.assertIsNone(batch._reuse_checkpoint_record(duplicate, reused))
                self.assertEqual(validate.call_count, 1)
            self.assertEqual(len(reused), 1)

    def test_checkpoint_reuse_rejects_artifacts_outside_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            destination = Path(tmp)
            artifact = Path(outside) / "outside.mp4"
            artifact.write_bytes(b"verified video artifact")
            digest = __import__("hashlib").sha256(artifact.read_bytes()).hexdigest()
            item = {
                "ok": True, "video_path": str(artifact),
                "qa": {"metadata": {"sha256": digest}},
            }
            with patch.object(batch, "validate_video") as validate:
                self.assertIsNone(batch._reuse_checkpoint_record(item, set(), destination=destination))
                validate.assert_not_called()

    def test_checkpoint_reuse_rejects_symlink_escape_from_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            destination = Path(tmp)
            artifact = Path(outside) / "outside.mp4"
            artifact.write_bytes(b"verified video artifact")
            link = destination / "linked.mp4"
            try:
                link.symlink_to(artifact)
            except (OSError, NotImplementedError):
                self.skipTest("symlink creation is unavailable on this platform")
            digest = __import__("hashlib").sha256(artifact.read_bytes()).hexdigest()
            item = {
                "ok": True, "video_path": str(link),
                "qa": {"metadata": {"sha256": digest}},
            }
            with patch.object(batch, "validate_video") as validate:
                self.assertIsNone(batch._reuse_checkpoint_record(item, set(), destination=destination))
                validate.assert_not_called()

    def test_checkpoint_reuse_rejects_missing_or_malformed_fingerprints(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact = Path(tmp) / "one.mp4"
            artifact.write_bytes(b"verified video artifact")
            item = {"ok": True, "video_path": str(artifact), "qa": {"metadata": {"sha256": "not-a-sha256"}}}
            with patch.object(batch, "validate_video") as validate:
                self.assertIsNone(batch._reuse_checkpoint_record(item, set()))
                validate.assert_not_called()

    def test_batch_execution_lock_rejects_concurrent_writer_and_releases(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp)
            with batch._batch_execution_lock(destination):
                with self.assertRaisesRegex(
                    RuntimeError, "content_batch_already_running_for_output_directory"
                ):
                    with batch._batch_execution_lock(destination):
                        pass
            with batch._batch_execution_lock(destination):
                self.assertTrue((destination / ".content-batch.lock").is_file())

    def test_cli_accepts_counts_above_legacy_fixed_workload_in_dry_run(self):
        with patch.object(sys, "argv", [
            "run-content-batch.py", "--originals", "251", "--variants", "749",
        ]):
            with patch.object(batch, "run_batch") as run:
                self.assertEqual(batch.main(), 0)
                run.assert_not_called()

    def test_cli_rejects_invalid_counts_before_preflight(self):
        with patch.object(sys, "argv", [
            "run-content-batch.py", "--execute", "--allow-cloud-tts", "--originals", "0",
        ]), patch.object(batch, "preflight_local_runtime") as preflight:
            with self.assertRaises(SystemExit) as raised:
                batch.main()
        self.assertEqual(raised.exception.code, 2)
        preflight.assert_not_called()

    def test_batch_rejects_nonpositive_original_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "original_count must be positive"):
                batch.run_batch(0, 100, output_dir=tmp)

    def test_default_command_is_dry_run(self):
        with patch.object(sys, "argv", ["run-content-batch.py"]):
            with patch.object(batch, "run_batch") as run:
                self.assertEqual(batch.main(), 0)
                run.assert_not_called()

    def test_resume_reuses_valid_completed_outputs_after_interruption(self):
        fake_renderer = types.ModuleType("video_maker")
        calls = {"generated": 0, "rendered": 0, "interrupt": True}

        def generate(channel_name, persona, topic, strict=False):
            calls["generated"] += 1
            if calls["generated"] == 2 and calls["interrupt"]:
                calls["interrupt"] = False
                raise KeyboardInterrupt("simulated_process_interruption")
            number = calls["generated"]
            return (f"Resume title {number}", [f"Resume sentence {number} part {i}." for i in range(1, 5)], "")

        def render(*args, **kwargs):
            calls["rendered"] += 1
            path = Path(kwargs["output_dir"]) / f"nexus-resume-test-{calls['rendered']}.mp4"
            path.write_bytes(b"generated artifact")
            return str(path), kwargs.get("title_override", "test"), kwargs.get("script_override", "")

        fake_renderer.render_pro_short = render
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(sys.modules, {"video_maker": fake_renderer}):
                with patch.object(batch, "generate_local_script", side_effect=generate):
                    with patch.object(batch, "validate_video", side_effect=lambda path: {
                        "ok": True, "errors": [], "checks": {},
                        "metadata": {"sha256": __import__("hashlib").sha256(Path(path).read_bytes()).hexdigest()},
                    }):
                        with patch.object(batch.time, "sleep"):
                            with self.assertRaises(KeyboardInterrupt):
                                batch.run_batch(output_dir=tmp)
                            self.assertTrue((Path(tmp) / "content-batch-checkpoint.json").is_file())
                            first_run_render_count = calls["rendered"]
                            checkpoint = __import__("json").loads(
                                (Path(tmp) / "content-batch-checkpoint.json").read_text(encoding="utf-8")
                            )
                            tampered_path = Path(checkpoint["records"][0]["video_path"])
                            tampered_path.write_bytes(b"tampered replacement artifact")
                            result = batch.run_batch(output_dir=tmp, resume=True)
            report = __import__("json").loads((Path(tmp) / "content-batch-report.json").read_text(encoding="utf-8"))

        self.assertEqual(first_run_render_count, 1)
        self.assertEqual(result, 0)
        self.assertEqual(report["successful_outputs"], 30)
        self.assertEqual(report["failed_outputs"], 0)
        self.assertTrue(report["resumed_from_checkpoint"])
        self.assertEqual(calls["rendered"], 31)
        self.assertEqual(sum(1 for item in report["records"] if item["id"] == "original-01"), 1)

    def test_qa_retry_removes_failed_artifact_and_aggregates_attempt_timings(self):
        fake_renderer = types.ModuleType("video_maker")
        rendered_paths = []

        def generate(channel_name, persona, topic, strict=False):
            number = len(rendered_paths) + 1
            return (f"Title {number}", [f"Sentence {number} part {i}." for i in range(1, 5)], "")

        def render(*args, **kwargs):
            path = Path(tempfile.gettempdir()) / f"nexus-qa-retry-{len(rendered_paths)}.mp4"
            path.write_bytes(b"generated artifact")
            rendered_paths.append(path)
            return str(path), kwargs.get("title_override", "test"), kwargs.get("script_override", "")

        fake_renderer.render_pro_short = render
        qa_calls = {"count": 0}

        def validate(path):
            qa_calls["count"] += 1
            if qa_calls["count"] == 1:
                return {"ok": False, "errors": ["simulated_invalid_media"], "checks": {"audio_stream_present": False}}
            return {"ok": True, "errors": [], "checks": {"audio_stream_present": True}}

        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(sys.modules, {"video_maker": fake_renderer}):
                with patch.object(batch, "generate_local_script", side_effect=generate):
                    with patch.object(batch, "validate_video", side_effect=validate):
                        with patch.object(batch.time, "sleep"):
                            result = batch.run_batch(output_dir=tmp)
            report = __import__("json").loads((Path(tmp) / "content-batch-report.json").read_text(encoding="utf-8"))

        first = report["records"][0]
        self.assertEqual(result, 0)
        self.assertEqual(first["render_attempts"], 2)
        self.assertEqual(len(first["attempt_stage_seconds"]), 2)
        self.assertAlmostEqual(
            first["stage_seconds"]["render_and_tts"],
            sum(item["render_and_tts"] for item in first["attempt_stage_seconds"]),
            places=3,
        )
        self.assertAlmostEqual(
            first["stage_seconds"]["media_qa"],
            sum(item["media_qa"] for item in first["attempt_stage_seconds"]),
            places=3,
        )
        self.assertEqual(first["retry_errors"][0]["stage"], "media_qa")
        self.assertFalse(rendered_paths[0].exists())
        self.assertTrue(Path(first["video_path"]).exists())

    def test_executes_thirteen_originals_and_seventeen_platform_variants(self):
        fake_renderer = types.ModuleType("video_maker")
        calls = {"generated": 0, "rendered": 0}
        rendered_output_dirs = []

        def generate(channel_name, persona, topic, strict=False):
            calls["generated"] += 1
            number = calls["generated"]
            return (
                f"Unique title {number}",
                [f"Unique sentence {number} part {part}." for part in range(1, 5)],
                "",
            )

        def render(*args, **kwargs):
            calls["rendered"] += 1
            rendered_output_dirs.append(kwargs.get("output_dir"))
            if calls["rendered"] == 1:
                raise RuntimeError("simulated_transient_tts_failure")
            path = Path(kwargs["output_dir"]) / f"nexus-batch-test-{calls['rendered']}.mp4"
            path.write_bytes(b"generated artifact")
            return str(path), kwargs.get("title_override", "test"), kwargs.get("script_override", "")

        fake_renderer.render_pro_short = render
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(sys.modules, {"video_maker": fake_renderer}):
                with patch.object(batch, "generate_local_script", side_effect=generate):
                    with patch.object(batch, "validate_video", return_value={
                        "ok": True, "errors": [],
                        "checks": {"vertical_1080x1920": True, "h264_video": True},
                        "warnings": ["audio_mean_volume_too_low"],
                        "signal_analysis": {"available": True, "metrics": {"mean_volume_db": "-42.0"}},
                    }):
                        result = batch.run_batch(output_dir=tmp)

            report = __import__("json").loads((Path(tmp) / "content-batch-report.json").read_text(encoding="utf-8"))

        self.assertEqual(result, 0)
        self.assertEqual(calls["generated"], 30)
        self.assertEqual(calls["rendered"], 31)
        self.assertEqual(set(rendered_output_dirs), {tmp})
        self.assertTrue(all(Path(item["video_path"]).parent == Path(tmp) for item in report["records"] if item.get("ok")))
        self.assertEqual(report["target"]["originals"], 13)
        self.assertEqual(report["target"]["platform_variants"], 17)
        self.assertEqual(report["successful_outputs"], 30)
        self.assertEqual(report["failed_outputs"], 0)
        self.assertEqual(report["records"][0]["render_attempts"], 2)
        self.assertTrue(report["records"][0]["editorial_review"]["human_review_required"])
        self.assertFalse(report["records"][0]["editorial_review"]["factuality_verified"])
        self.assertEqual(report["records"][0]["factuality_review"]["unverified_claim_count"], 4)
        self.assertFalse(report["records"][0]["factuality_review"]["factuality_verified"])
        self.assertEqual(report["quality_summary"]["factuality_review"]["records"], 30)
        self.assertEqual(report["quality_summary"]["factuality_review"]["unverified_claim_count"], 120)
        self.assertFalse(report["quality_summary"]["factuality_review"]["source_linkage_available"])
        self.assertEqual(report["quality_summary"]["editorial_review"]["records"], 30)
        self.assertFalse(report["quality_summary"]["editorial_review"]["semantic_originality_verified"])
        self.assertEqual(report["records"][0]["retry_errors"][0]["stage"], "render_and_tts")
        self.assertEqual(sum(report["platform_variant_counts"].values()), 17)
        self.assertEqual(report["quality_summary"]["by_kind"]["original"]["successful"], 13)
        self.assertEqual(report["quality_summary"]["by_kind"]["platform_variant"]["successful"], 17)
        self.assertEqual(sum(item["successful"] for item in report["quality_summary"]["by_platform"].values()), 17)
        self.assertEqual(report["quality_summary"]["successful_records_with_video_path"], 30)
        self.assertEqual(report["quality_summary"]["duplicate_video_paths"], 0)
        self.assertEqual(report["quality_summary"]["platform_metadata_drafts"], 17)
        self.assertEqual(report["quality_summary"]["metadata_review_required"], 17)
        self.assertEqual(report["quality_summary"]["metadata_upload_authorized"], 0)
        self.assertEqual(report["quality_summary"]["metadata_publish_authorized"], 0)
        self.assertIn("render_and_tts", report["quality_summary"]["stage_timings"])
        self.assertEqual(report["quality_summary"]["qa_check_counts"]["vertical_1080x1920"]["passed"], 30)
        self.assertEqual(report["quality_summary"]["qa_check_counts"]["h264_video"]["passed"], 30)
        self.assertEqual(report["quality_summary"]["qa_error_counts"], {})
        self.assertEqual(report["quality_summary"]["qa_warning_counts"]["audio_mean_volume_too_low"], 30)
        self.assertEqual(report["quality_summary"]["signal_analysis_available"], 30)
        variants = [item for item in report["records"] if item["kind"] == "platform_variant"]
        self.assertEqual(len(variants), 17)
        self.assertTrue(all(item["platform_metadata"]["review_required"] for item in variants))
        self.assertTrue(all(not item["platform_metadata"]["publish_authorized"] for item in variants))
        self.assertFalse(report["safety"]["uploads_performed"])
        self.assertFalse(report["safety"]["public_posts_performed"])


if __name__ == "__main__":
    unittest.main()
