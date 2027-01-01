from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from uuid import uuid4

from fastapi import HTTPException

try:
    import api_server as api
except ModuleNotFoundError as exc:  # the light CI job has no video packages
    raise unittest.SkipTest(str(exc)) from exc

ROOT = Path(__file__).resolve().parents[1]
ME = str(uuid4())
WS = f"wsp_{uuid4()}"
REQUEST = SimpleNamespace(state=SimpleNamespace(hosted_user={"user_id": ME}))


class Client:
    def __init__(self, role):
        self.role, self.calls = role, []

    def select(self, table, params):
        self.calls.append(("select", table, params))
        return [{"role": self.role}] if table == "workspace_members" else []

    def rpc(self, name, payload):
        self.calls.append(("rpc", name, payload))
        return []

    def delete(self, table, params):
        self.calls.append(("delete", table, params))


def run(role, call):
    client = Client(role)
    with patch.object(api, "_hosted_rest_client", return_value=client):
        try:
            return call(), client
        except HTTPException as exc:
            return exc.status_code, client


def test_only_the_owner_gives_changes_and_ends_access():
    for role, call in ((role, call) for role in ("admin", "editor", "viewer") for call in (lambda: api.hosted_workspace_invite(WS, api.WorkspaceInviteReq(email="a@b.co", role="editor"), REQUEST),
                 lambda: api.hosted_workspace_invite_remove(WS, api.WorkspaceInviteRemoveReq(email="a@b.co"), REQUEST),
                 lambda: api.hosted_workspace_member_remove(WS, uuid4(), REQUEST))):
        result, client = run(role, call)
        assert result == 403 and not [c for c in client.calls if c[0] != "select"]


def test_the_owner_cannot_be_removed_and_cannot_be_invited_as_owner():
    from uuid import UUID
    assert run("owner", lambda: api.hosted_workspace_member_remove(WS, UUID(ME), REQUEST))[0] == 400
    _, client = run("owner", lambda: api.hosted_workspace_member_remove(WS, uuid4(), REQUEST))
    assert client.calls[-1][2]["role"] == "neq.owner"
    try:
        api.WorkspaceInviteReq(email="a@b.co", role="owner")
    except ValueError:
        return
    raise AssertionError("an invite may not carry the owner role")


def test_an_editor_orders_but_does_not_give_the_final_approval():
    for call in (lambda: api.hosted_lipsync_order_approve(WS, uuid4(), REQUEST),
                 lambda: api.hosted_lipsync_order_reject(WS, uuid4(), api.LipsyncOrderRejectReq(reason="x"), REQUEST)):
        result, client = run("editor", call)
        assert result == 403 and not [c for c in client.calls if c[0] == "rpc"]
        assert run("admin", call)[0] != 403


def test_joining_needs_a_confirmed_address_and_never_changes_an_existing_role():
    sql = (ROOT / "supabase/migrations/20270102120000_nexus_workspace_invites.sql").read_text(encoding="utf-8")
    accept = sql.split("FUNCTION public.accept_workspace_invites()")[1].split("$function$;")[0]
    assert "email_confirmed_at IS NOT NULL" in accept and "DO NOTHING" in accept and "auth.uid()" in accept
    assert "GRANT EXECUTE ON FUNCTION public.accept_workspace_invites() TO authenticated" in sql
    assert " TO anon" not in sql
