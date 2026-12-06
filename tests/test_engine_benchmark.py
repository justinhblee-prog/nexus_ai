import importlib.util
import unittest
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


if __name__ == "__main__":
    unittest.main()
