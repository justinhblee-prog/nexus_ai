import types
import unittest
import uuid

try:
    from fastapi import HTTPException

    import api_server
except ModuleNotFoundError as exc:  # lightweight CI installs omit provider/generation deps
    raise unittest.SkipTest(f"api_server runtime dependency missing: {exc}") from exc

WS = "wsp_d32a2b5b-2feb-4324-9c4e-4e2ea8c235f5"
A = uuid.UUID("11111111-1111-4111-8111-111111111111")
B = uuid.UUID("22222222-2222-4222-8222-222222222222")


class FakeClient:
    def __init__(self, rows=None, member=True, update_rows=None):
        self.rows = rows or []
        self.member = member
        self.update_rows = update_rows
        self.calls = []

    def select(self, table, params):
        self.calls.append(("select", table, dict(params)))
        if table == "workspace_members":
            return [{"role": "editor"}] if self.member else []
        return list(self.rows)

    def update(self, table, params, payload, select_params=None, prefer=None):
        self.calls.append(("update", table, dict(params), dict(payload), select_params, prefer))
        return self.update_rows if self.update_rows is not None else []


def _request():
    return types.SimpleNamespace(state=types.SimpleNamespace(hosted_user={"user_id": "u-1"}))


class ProductionRequestsApiTests(unittest.TestCase):
    def _with_client(self, client):
        original = api_server._hosted_rest_client
        api_server._hosted_rest_client = lambda request: client
        self.addCleanup(setattr, api_server, "_hosted_rest_client", original)

    def test_list_hides_archived_by_default_and_orders_newest_first(self):
        client = FakeClient(rows=[{"request_id": str(A), "title": "x"}])
        self._with_client(client)
        out = api_server.hosted_production_requests_list(WS, _request())
        self.assertEqual(out["items"][0]["request_id"], str(A))
        _kind, table, params = client.calls[-1]
        self.assertEqual(table, "production_requests")
        self.assertEqual(params["workspace_id"], f"eq.{WS}")
        self.assertEqual(params["archived_at"], "is.null")
        self.assertTrue(params["order"].startswith("created_at.desc"))

    def test_list_can_include_archived(self):
        client = FakeClient()
        self._with_client(client)
        api_server.hosted_production_requests_list(WS, _request(), include_archived=True)
        self.assertNotIn("archived_at", client.calls[-1][2])

    def test_archive_updates_only_unarchived_rows_in_this_workspace(self):
        client = FakeClient(update_rows=[{"request_id": str(A)}, {"request_id": str(B)}])
        self._with_client(client)
        req = api_server.ProductionRequestsArchiveReq(request_ids=[B, A, A])
        out = api_server.hosted_production_requests_archive(WS, req, _request())
        self.assertEqual(out["archived"], 2)
        call = client.calls[-1]
        self.assertEqual(call[0], "update")
        params, payload = call[2], call[3]
        self.assertEqual(params["workspace_id"], f"eq.{WS}")
        self.assertEqual(params["archived_at"], "is.null")
        self.assertEqual(params["request_id"], f"in.({A},{B})")  # de-duplicated and sorted
        self.assertEqual(payload["status"], "archived")  # the table requires status and archived_at together
        self.assertTrue(payload["archived_at"])
        self.assertEqual(call[5], "return=representation")

    def test_archive_reports_zero_when_rls_denies_or_nothing_matches(self):
        client = FakeClient(update_rows=[])
        self._with_client(client)
        out = api_server.hosted_production_requests_archive(
            WS, api_server.ProductionRequestsArchiveReq(request_ids=[A]), _request()
        )
        self.assertEqual(out["archived"], 0)

    def test_non_members_are_rejected_before_any_write(self):
        client = FakeClient(member=False)
        self._with_client(client)
        with self.assertRaises(HTTPException) as ctx:
            api_server.hosted_production_requests_archive(
                WS, api_server.ProductionRequestsArchiveReq(request_ids=[A]), _request()
            )
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertFalse([c for c in client.calls if c[0] == "update"])

    def test_request_validation_limits(self):
        with self.assertRaises(Exception):
            api_server.ProductionRequestsArchiveReq(request_ids=[])
        with self.assertRaises(Exception):
            api_server.ProductionRequestsArchiveReq(request_ids=[uuid.uuid4() for _ in range(101)])
        with self.assertRaises(Exception):
            api_server.ProductionRequestsArchiveReq(request_ids=["not-a-uuid"])

    def test_nothing_is_ever_deleted(self):
        src = open(api_server.__file__, encoding="utf-8").read()
        block = src.split("def hosted_production_requests_list")[1].split("def _workspace_preferences_locale_missing")[0]
        self.assertNotIn("client.delete(", block)


if __name__ == "__main__":
    unittest.main()
