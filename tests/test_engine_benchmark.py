import importlib.util
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "benchmark-render-throughput.py"
SPEC = importlib.util.spec_from_file_location("nexus_benchmark", SCRIPT)
benchmark = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(benchmark)


class EngineBenchmarkTests(unittest.TestCase):
    def test_default_benchmark_is_dry_run_and_never_renders(self):
        result = benchmark.run_benchmark()
        self.assertEqual(result["mode"], "dry-run")
        self.assertEqual(result["target_outputs"], 30)
        self.assertTrue(result["execution_required"])
        self.assertEqual(result["workers"], 1)

    def test_dry_run_accepts_custom_output_target(self):
        result = benchmark.run_benchmark(count=12, duration=5)
        self.assertEqual(result["target_outputs"], 12)
        self.assertEqual(result["clip_duration_seconds"], 5)
        parallel = benchmark.run_benchmark(count=12, duration=5, workers=3)
        self.assertEqual(parallel["workers"], 3)
        self.assertIn("--workers 3", parallel["command"])

    def test_rejects_unsafe_count_duration_and_timeout(self):
        for kwargs in ({"count": 0}, {"count": 101}, {"duration": 0}, {"duration": 31}, {"timeout": 9}, {"timeout": 1801}, {"workers": 0}, {"workers": 9}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                benchmark.run_benchmark(**kwargs)

    
    def test_execute_uses_bounded_parallel_workers_and_reports_all_outputs(self):
        barrier = threading.Barrier(2)
        lock = threading.Lock()
        active = {"count": 0, "maximum": 0}

        def fake_render(command, **kwargs):
            with lock:
                active["count"] += 1
                active["maximum"] = max(active["maximum"], active["count"])
            try:
                barrier.wait(timeout=5)
                Path(command[-1]).write_bytes(b"synthetic-mp4")
                return SimpleNamespace(returncode=0, stderr="")
            finally:
                with lock:
                    active["count"] -= 1

        fake_media = SimpleNamespace(get_ffmpeg_exe=lambda: "ffmpeg")
        with tempfile.TemporaryDirectory() as output_dir:
            with patch.dict("sys.modules", {"imageio_ffmpeg": fake_media}):
                with patch.object(benchmark, "select_video_encoder", return_value="libx264"):
                    with patch.object(benchmark.subprocess, "run", side_effect=fake_render):
                        with patch.object(benchmark, "validate_video", return_value={"ok": True, "errors": [], "metadata": {"duration_seconds": 1}}):
                            result = benchmark.run_benchmark(count=4, duration=1, output_dir=output_dir, execute=True, workers=2)

        self.assertEqual(active["maximum"], 2)
        self.assertEqual(result["successful_outputs"], 4)
        self.assertEqual(result["failed_outputs"], 0)
        self.assertEqual(result["workers"], 2)
        self.assertEqual([record["index"] for record in result["records"]], [1, 2, 3, 4])


if __name__ == "__main__":
    unittest.main()
