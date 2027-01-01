-- NEXUS: let the workspace owner give other people access by e-mail, and keep the final approval with owner/admin.
--
-- Flow: the owner names an e-mail and a role -> that person signs up or signs in with the same, CONFIRMED e-mail ->
-- accept_workspace_invites() adds the membership. No mail is sent and no secret link exists: owning the confirmed
-- address is the proof. An invite never changes the role of someone who is already a member.
--
-- ADDITIVE: one table, three functions, one trigger. No row, policy or grant of an existing object is removed.
-- NOT applied to the live project without a separately approved migration window.

CREATE TABLE IF NOT EXISTS public.workspace_invites (
  workspace_id text NOT NULL REFERENCES public.workspaces(workspace_id) ON DELETE CASCADE,
  email text NOT NULL CHECK (email = lower(btrim(email)) AND char_length(email) <= 254 AND email ~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'),
  role text NOT NULL CHECK (role IN ('admin','editor','viewer')),
  created_by uuid DEFAULT auth.uid() REFERENCES auth.users(id) ON DELETE SET NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz NOT NULL DEFAULT now() + interval '14 days' CHECK (expires_at <= created_at + interval '31 days'),
  accepted_at timestamptz,
  accepted_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
  PRIMARY KEY (workspace_id, email)
);
CREATE INDEX IF NOT EXISTS workspace_invites_open_email_idx ON public.workspace_invites (email) WHERE accepted_at IS NULL;
ALTER TABLE public.workspace_invites ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.workspace_invites FROM PUBLIC, anon, authenticated;
GRANT SELECT, DELETE ON public.workspace_invites TO authenticated;

CREATE POLICY workspace_invites_owner_read ON public.workspace_invites FOR SELECT TO authenticated
  USING ((SELECT private.is_workspace_owner(workspace_invites.workspace_id)));
CREATE POLICY workspace_invites_owner_delete ON public.workspace_invites FOR DELETE TO authenticated
  USING ((SELECT private.is_workspace_owner(workspace_invites.workspace_id)));

-- Only the owner invites. A repeated invite for the same address renews it.
CREATE OR REPLACE FUNCTION public.workspace_invite_create(p_workspace_id text, p_email text, p_role text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $function$
DECLARE
  v_email text := lower(btrim(coalesce(p_email, '')));
  v_row public.workspace_invites%ROWTYPE;
BEGIN
  IF auth.uid() IS NULL OR NOT private.is_workspace_owner(p_workspace_id) THEN
    RAISE EXCEPTION 'workspace owner required' USING ERRCODE = '42501';
  END IF;
  IF p_role IS NULL OR p_role NOT IN ('admin','editor','viewer') THEN
    RAISE EXCEPTION 'role is invalid' USING ERRCODE = '22023';
  END IF;
  IF EXISTS (SELECT 1 FROM public.workspace_members m JOIN auth.users u ON u.id = m.user_id
              WHERE m.workspace_id = p_workspace_id AND lower(u.email) = v_email) THEN
    RAISE EXCEPTION 'already a member' USING ERRCODE = '23505';
  END IF;
  IF (SELECT count(*) FROM public.workspace_invites WHERE workspace_id = p_workspace_id AND accepted_at IS NULL AND expires_at > now()) >= 50 THEN
    RAISE EXCEPTION 'too many open invites' USING ERRCODE = '54000';
  END IF;
  INSERT INTO public.workspace_invites AS i (workspace_id, email, role, created_by)
  VALUES (p_workspace_id, v_email, p_role, auth.uid())
  ON CONFLICT (workspace_id, email) DO UPDATE
    SET role = excluded.role, created_by = excluded.created_by, created_at = now(),
        expires_at = now() + interval '14 days', accepted_at = NULL, accepted_by = NULL
  RETURNING * INTO v_row;
  RETURN jsonb_build_object('email', v_row.email, 'role', v_row.role, 'expires_at', v_row.expires_at);
END;
$function$;

-- Called after every sign-in. Only the caller's own confirmed address counts.
CREATE OR REPLACE FUNCTION public.accept_workspace_invites()
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $function$
DECLARE
  v_uid uuid := auth.uid();
  v_email text;
  v_joined jsonb;
BEGIN
  IF v_uid IS NULL THEN
    RAISE EXCEPTION 'sign in required' USING ERRCODE = '28000';
  END IF;
  SELECT lower(u.email) INTO v_email FROM auth.users u WHERE u.id = v_uid AND u.email_confirmed_at IS NOT NULL;
  IF v_email IS NULL THEN
    RETURN '[]'::jsonb;
  END IF;
  WITH taken AS (
    UPDATE public.workspace_invites SET accepted_at = now(), accepted_by = v_uid
     WHERE email = v_email AND accepted_at IS NULL AND expires_at > now()
    RETURNING workspace_id, role
  ), added AS (
    INSERT INTO public.workspace_members (workspace_id, user_id, role)
    SELECT workspace_id, v_uid, role FROM taken
    ON CONFLICT (workspace_id, user_id) DO NOTHING
    RETURNING workspace_id
  )
  SELECT coalesce(jsonb_agg(workspace_id), '[]'::jsonb) INTO v_joined FROM added;
  RETURN v_joined;
END;
$function$;

-- Names for the people list: owners and admins see the e-mail of their own members only.
CREATE OR REPLACE FUNCTION public.workspace_member_list(p_workspace_id text)
RETURNS jsonb LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = '' AS $function$
BEGIN
  IF auth.uid() IS NULL OR NOT private.has_workspace_role(p_workspace_id, ARRAY['owner','admin']) THEN
    RAISE EXCEPTION 'workspace owner or admin required' USING ERRCODE = '42501';
  END IF;
  RETURN (SELECT coalesce(jsonb_agg(jsonb_build_object('user_id', m.user_id, 'email', u.email, 'role', m.role, 'created_at', m.created_at) ORDER BY m.created_at), '[]'::jsonb)
            FROM public.workspace_members m JOIN auth.users u ON u.id = m.user_id WHERE m.workspace_id = p_workspace_id);
END;
$function$;

REVOKE ALL ON FUNCTION public.workspace_invite_create(text, text, text) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.accept_workspace_invites() FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.workspace_member_list(text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.workspace_invite_create(text, text, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.accept_workspace_invites() TO authenticated;
GRANT EXECUTE ON FUNCTION public.workspace_member_list(text) TO authenticated;

-- Final approval of a home-PC video belongs to owner/admin, whatever route the change comes from. Editors keep
-- ordering, cancelling and correcting. Service and X-Api-Key calls have no auth.uid(); their own functions already
-- accept only what a person approved.
CREATE OR REPLACE FUNCTION private.lipsync_approval_needs_admin()
RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $function$
BEGIN
  IF auth.uid() IS NOT NULL AND NEW.kind = 'lipsync_video' AND NEW.status IN ('approved','published')
     AND (TG_OP = 'INSERT' OR OLD.status IS DISTINCT FROM NEW.status)
     AND NOT private.has_workspace_role(NEW.workspace_id, ARRAY['owner','admin']) THEN
    RAISE EXCEPTION 'workspace owner or admin required for the final approval' USING ERRCODE = '42501';
  END IF;
  RETURN NEW;
END;
$function$;
REVOKE ALL ON FUNCTION private.lipsync_approval_needs_admin() FROM PUBLIC, anon, authenticated;
DROP TRIGGER IF EXISTS production_requests_lipsync_approval_guard ON public.production_requests;
CREATE TRIGGER production_requests_lipsync_approval_guard
  BEFORE INSERT OR UPDATE ON public.production_requests
  FOR EACH ROW EXECUTE FUNCTION private.lipsync_approval_needs_admin();
