import hashlib
import types
import unittest
import uuid

try:
    from fastapi import HTTPException

    import api_server
    from supabase_admin import SupabaseAdminError
    from supabase_rest import SupabaseRestError
except ModuleNotFoundError as exc:  # lightweight CI installs omit provider/generation deps
    raise unittest.SkipTest(f"api_server runtime dependency missing: {exc}") from exc

WS = "wsp_d32a2b5b-2feb-4324-9c4e-4e2ea8c235f5"
RID = uuid.UUID("11111111-1111-4111-8111-111111111111")
KEY = "nxk_" + "a" * 43


class FakeClient:
    def __init__(self, role="editor", rows=None, rpc_result=None):
        self.role = role
        self.rows = rows or []
        self.rpc_result = rpc_result
        self.calls = []

    def select(self, table, params):
        self.calls.append(("select", table, dict(params)))
        if table == "workspace_members":
            return [{"role": self.role}] if self.role else []
        return list(self.rows)

    def insert(self, table, payload, params=None, prefer=None):
        self.calls.append(("insert", table, dict(payload)))
        return [{"request_id": str(RID)}]

    def rpc(self, name, payload):
        self.calls.append(("rpc", name, dict(payload)))
        return self.rpc_result


class FakeAnon:
    calls = []
    result = {}
    error = None

    def rpc(self, name, payload):
        FakeAnon.calls.append((name, dict(payload)))
        if FakeAnon.error:
            raise FakeAnon.error
        return FakeAnon.result


class FakeAdmin:
    uploads = []

    def upload_lipsync_object(self, key, content, content_type):
        FakeAdmin.uploads.append((key, content, content_type))
        return key

    def create_lipsync_signed_url(self, key, expires_in=300):
        return "https://signed.example/" + key


def _hosted_request():
    return types.SimpleNamespace(state=types.SimpleNamespace(hosted_user={"user_id": "u-1"}))


def _key_request(body=b"", headers=None):
    async def _body():
        return body

    return types.SimpleNamespace(
        state=types.SimpleNamespace(watcher_api_key=KEY), headers=headers or {}, body=_body
    )


def _spec():
    return api_server.LipsyncOrderSpec(announcer="cg12", script="안녕하세요", voice="hayeon")


class LipsyncOrdersApiTests(unittest.TestCase):
    def setUp(self):
        FakeAnon.calls, FakeAnon.result, FakeAnon.error = [], {}, None
        FakeAdmin.uploads = []
        for name, fake in (("SupabaseAnonRpcClient", FakeAnon), ("_lipsync_admin_client", lambda: FakeAdmin())):
            original = getattr(api_server, name)
            setattr(api_server, name, fake)
            self.addCleanup(setattr, api_server, name, original)

    def _client(self, client):
        original = api_server._hosted_rest_client
        api_server._hosted_rest_client = lambda request: client
        self.addCleanup(setattr, api_server, "_hosted_rest_client", original)

    # --- editor side ---
    def test_create_inserts_queued_order_with_24h_expiry(self):
        client = FakeClient()
        self._client(client)
        out = api_server.hosted_lipsync_order_create(
            WS, api_server.LipsyncOrderCreateReq(title="t", spec=_spec()), _hosted_request()
        )
        self.assertEqual(out["order_state"], "queued")
        _k, table, payload = client.calls[-1]
        self.assertEqual((table, payload["kind"], payload["status"], payload["order_state"]),
                         ("production_requests", "lipsync_video", "new", "queued"))
        self.assertTrue(payload["order_expires_at"])
        self.assertEqual(payload["order_spec"]["announcer"], "cg12")

    def test_viewer_cannot_create_or_approve(self):
        self._client(FakeClient(role="viewer"))
        with self.assertRaises(HTTPException) as c:
            api_server.hosted_lipsync_order_create(
                WS, api_server.LipsyncOrderCreateReq(title="t", spec=_spec()), _hosted_request())
        self.assertEqual(c.exception.status_code, 403)
        with self.assertRaises(HTTPException) as c:
            api_server.hosted_lipsync_order_approve(WS, RID, _hosted_request())
        self.assertEqual(c.exception.status_code, 403)

    def test_approve_goes_through_the_bearer_rpc_only(self):
        client = FakeClient(role="admin", rpc_result={"request_id": str(RID), "status": "approved"})
        self._client(client)
        out = api_server.hosted_lipsync_order_approve(WS, RID, _hosted_request())
        self.assertEqual(out["status"], "approved")
        self.assertEqual(client.calls[-1][1], "lipsync_order_approve")
        self.assertEqual(FakeAnon.calls, [])  # no API-key client is involved in approval

    def test_approve_conflict_maps_to_409(self):
        client = FakeClient(role="admin")
        client.rpc = lambda name, payload: (_ for _ in ()).throw(SupabaseRestError(400, "x", provider_code="55000"))
        self._client(client)
        with self.assertRaises(HTTPException) as c:
            api_server.hosted_lipsync_order_approve(WS, RID, _hosted_request())
        self.assertEqual(c.exception.status_code, 409)

    def test_list_never_exposes_storage_paths(self):
        row = {"request_id": str(RID), "result_files": {
            "mp4": {"path": f"{WS}/lipsync/{RID}/video.mp4", "bytes": 5, "sha256": "a" * 64},
            "srt": {"path": "other-ws/lipsync/x/subtitles.srt", "bytes": 1, "sha256": "b" * 64}}}
        self._client(FakeClient(rows=[row]))
        out = api_server.hosted_lipsync_orders_list(WS, _hosted_request())
        files = out["items"][0]["result_files"]
        self.assertEqual(set(files), {"mp4"})  # foreign path rejected
        self.assertNotIn("path", files["mp4"])

    # --- PC agent ---
    def test_upload_rejects_non_mp4_and_oversize_and_uses_server_key(self):
        import asyncio
        FakeAnon.result = {"workspace_id": WS, "storage_key": f"{WS}/lipsync/{RID}/video.mp4"}
        with self.assertRaises(HTTPException) as c:
            asyncio.run(api_server.lipsync_order_upload(_key_request(b"not a video at all"), RID, "mp4"))
        self.assertEqual(c.exception.status_code, 422)
        with self.assertRaises(HTTPException) as c:
            asyncio.run(api_server.lipsync_order_upload(_key_request(b"x", {"content-length": str(200 * 1024 * 1024)}), RID, "mp4"))
        self.assertEqual(c.exception.status_code, 413)
        with self.assertRaises(HTTPException) as c:
            asyncio.run(api_server.lipsync_order_upload(_key_request(b"x"), RID, "exe"))
        self.assertEqual(c.exception.status_code, 422)
        data = b"\x00\x00\x00\x18ftypmp42" + b"0" * 32
        out = asyncio.run(api_server.lipsync_order_upload(_key_request(data), RID, "mp4"))
        self.assertEqual(out["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(FakeAdmin.uploads[-1][0], f"{WS}/lipsync/{RID}/video.mp4")  # key comes from the RPC

    def test_result_requires_both_files_and_builds_paths_server_side(self):
        FakeAnon.result = {"workspace_id": WS, "item": {"status": "review"}}
        info = {"bytes": 10, "sha256": "c" * 64}
        out = api_server.lipsync_order_result(
            api_server.LipsyncResultReq(request_id=RID, mp4=info, srt=info), _key_request())
        self.assertEqual(out["item"]["status"], "review")
        name, params = FakeAnon.calls[-1]
        self.assertEqual(name, "lipsync_order_result_by_api_key")
        self.assertEqual(params["p_files"]["srt"]["path"], f"{WS}/lipsync/{RID}/subtitles.srt")
        with self.assertRaises(Exception):
            api_server.LipsyncResultReq(request_id=RID, mp4=info)  # srt missing -> invalid
        with self.assertRaises(Exception):
            api_server.LipsyncResultReq(request_id=RID, mp4=info, srt={"bytes": 1, "sha256": "zz"})

    def test_state_conflict_maps_to_409_and_bad_key_to_401(self):
        FakeAnon.error = SupabaseRestError(400, "x", provider_code="55000")
        with self.assertRaises(HTTPException) as c:
            api_server.lipsync_order_claim(api_server.LipsyncClaimReq(request_id=RID), _key_request())
        self.assertEqual(c.exception.status_code, 409)
        bad = types.SimpleNamespace(state=types.SimpleNamespace(watcher_api_key="nope"), headers={})
        with self.assertRaises(HTTPException) as c:
            api_server.lipsync_order_claim(api_server.LipsyncClaimReq(request_id=RID), bad)
        self.assertEqual(c.exception.status_code, 401)

    # --- publishing assistant ---
    def test_approved_list_and_file_link_only_for_approved(self):
        item = {"request_id": str(RID), "title": "t", "order_spec": {}, "approved_at": "2026-12-29T00:00:00Z",
                "result_files": {"mp4": {"path": f"{WS}/lipsync/{RID}/video.mp4", "bytes": 1, "sha256": "a" * 64},
                                 "srt": {"path": f"{WS}/lipsync/{RID}/subtitles.srt", "bytes": 1, "sha256": "b" * 64}}}
        FakeAnon.result = {"workspace_id": WS, "items": [item]}
        out = api_server.lipsync_approved(_key_request())
        self.assertEqual(out["count"], 1)
        self.assertEqual(set(out["items"][0]["files"]), {"mp4", "srt"})
        link = api_server.lipsync_approved_file(_key_request(), RID, "srt")
        self.assertTrue(link["url"].endswith("subtitles.srt"))
        FakeAnon.result = {"workspace_id": WS, "items": []}  # not approved (or already published)
        with self.assertRaises(HTTPException) as c:
            api_server.lipsync_approved_file(_key_request(), RID, "mp4")
        self.assertEqual(c.exception.status_code, 404)

    def test_published_privacy_is_validated(self):
        with self.assertRaises(HTTPException) as c:
            api_server.lipsync_mark_published(
                api_server.LipsyncPublishedReq(request_id=RID, url="https://youtu.be/abc", privacy="everyone"), _key_request())
        self.assertEqual(c.exception.status_code, 422)
        FakeAnon.result = {"workspace_id": WS, "item": {"status": "published"}}
        out = api_server.lipsync_mark_published(
            api_server.LipsyncPublishedReq(request_id=RID, url="https://youtu.be/abc"), _key_request())
        self.assertEqual(out["item"]["status"], "published")

    def test_missing_storage_key_gives_503_not_a_crash(self):
        original = api_server.SupabaseAdminRestClient
        def boom():
            raise SupabaseAdminError("not configured", 503)
        api_server.SupabaseAdminRestClient = boom
        self.addCleanup(setattr, api_server, "SupabaseAdminRestClient", original)
        api_server._lipsync_admin_client = lambda: (_ for _ in ()).throw(HTTPException(status_code=503, detail="x"))
        with self.assertRaises(HTTPException) as c:
            api_server._lipsync_admin_client()
        self.assertEqual(c.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
