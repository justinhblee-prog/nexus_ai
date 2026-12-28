import json
import unittest

from render_dispatch import request_render_worker


class _Resp:
    status = 204
    def __enter__(self): return self
    def __exit__(self, *a): return False


class RenderDispatchTests(unittest.TestCase):
    def test_unconfigured_is_noop(self):
        calls = []
        self.assertEqual(request_render_worker("wsp_abc", opener=lambda *a, **k: calls.append(a), environ={}), "unconfigured")
        self.assertEqual(calls, [])

    def test_dispatches_bounded_run_for_workspace(self):
        seen = {}
        def opener(request, timeout=0):
            seen["url"] = request.full_url
            seen["body"] = json.loads(request.data.decode())
            seen["auth"] = request.get_header("Authorization")
            return _Resp()
        result = request_render_worker("wsp_abc-1", opener=opener, environ={"NEXUS_RENDER_DISPATCH_TOKEN": "tok"})
        self.assertEqual(result, "requested")
        self.assertTrue(seen["url"].endswith("/actions/workflows/nexus-shorts-render-worker.yml/dispatches"))
        self.assertEqual(seen["body"]["inputs"], {"confirm_live_write": "true", "workspace_id": "wsp_abc-1", "max_jobs": "4"})
        self.assertEqual(seen["auth"], "Bearer tok")

    def test_failure_never_raises(self):
        def opener(*a, **k): raise OSError("network down")
        self.assertEqual(request_render_worker("wsp_abc", opener=opener, environ={"NEXUS_RENDER_DISPATCH_TOKEN": "tok"}), "failed")

    def test_rejects_bad_workspace_or_repo(self):
        env = {"NEXUS_RENDER_DISPATCH_TOKEN": "tok"}
        self.assertEqual(request_render_worker("../x", opener=lambda *a, **k: _Resp(), environ=env), "failed")
        env["NEXUS_RENDER_DISPATCH_REPO"] = "bad repo"
        self.assertEqual(request_render_worker("wsp_abc", opener=lambda *a, **k: _Resp(), environ=env), "failed")


if __name__ == "__main__":
    unittest.main()
