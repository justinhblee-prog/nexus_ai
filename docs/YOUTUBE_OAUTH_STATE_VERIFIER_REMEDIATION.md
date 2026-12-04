# YouTube OAuth PKCE verifier minimization

**Status:** remediation designed; not applied to the live Supabase project.

**Verified on:** 2026-11-29  
**Project:** `ai_studio` (`lmdhgqfqvfyymfrovaty`)  
**Function:** `public.consume_youtube_oauth_state(text)`  
**Table:** `private.youtube_oauth_states`

## Finding

The live function currently updates only `consumed_at` and returns `code_verifier` from the updated row. It is executable only by `service_role` (verified: `anon=false`, `authenticated=false`, `service_role=true`), so this is not an anonymous Data API exposure. It is a data-minimization issue: consumed/expired PKCE verifiers remain stored.

Read-only live counts:

- OAuth state rows: 13
- Expired rows: 13
- Consumed rows: 7
- Consumed rows still retaining a verifier: 7

The verifier is needed exactly once by the callback to exchange the authorization code. It must be captured while the row is locked, returned to the trusted server caller, and cleared in the same transaction.

## Migration SQL to generate with the Supabase CLI

Do not edit the already-applied historical migration. Generate a new timestamped migration with `supabase migration new nexus_oauth_state_verifier_minimization` in the authorized local checkout, then use the following SQL as its contents:

```sql
-- Existing one-time states can no longer be exchanged. Remove their residual PKCE material.
UPDATE private.youtube_oauth_states
SET code_verifier = NULL
WHERE code_verifier IS NOT NULL
  AND (consumed_at IS NOT NULL OR expires_at <= now());

CREATE OR REPLACE FUNCTION public.consume_youtube_oauth_state(p_state_hash text)
RETURNS TABLE (
  user_id uuid,
  workspace_id text,
  provider text,
  redirect_uri text,
  return_uri text,
  code_verifier text
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
  v_user_id uuid;
  v_workspace_id text;
  v_provider text;
  v_redirect_uri text;
  v_return_uri text;
  v_code_verifier text;
BEGIN
  IF COALESCE(auth.jwt() ->> 'role', '') <> 'service_role' THEN
    RAISE EXCEPTION 'service_role required' USING ERRCODE = '42501';
  END IF;

  -- Lock the single valid state and capture its verifier before clearing it.
  SELECT s.user_id, s.workspace_id, s.provider, s.redirect_uri,
         s.return_uri, s.code_verifier
    INTO v_user_id, v_workspace_id, v_provider, v_redirect_uri,
         v_return_uri, v_code_verifier
  FROM private.youtube_oauth_states AS s
  WHERE s.state_hash = p_state_hash
    AND s.consumed_at IS NULL
    AND s.expires_at > now()
  FOR UPDATE;

  IF NOT FOUND THEN
    RETURN;
  END IF;

  -- The row lock serializes competing callbacks. The verifier is cleared
  -- before this function returns and cannot be retrieved by a replay.
  UPDATE private.youtube_oauth_states AS s
  SET consumed_at = now(),
      code_verifier = NULL
  WHERE s.state_hash = p_state_hash
    AND s.consumed_at IS NULL
    AND s.expires_at > now();

  IF NOT FOUND THEN
    RETURN;
  END IF;

  RETURN QUERY
  SELECT v_user_id, v_workspace_id, v_provider, v_redirect_uri,
         v_return_uri, v_code_verifier;
END;
$function$;

REVOKE ALL ON FUNCTION public.consume_youtube_oauth_state(text)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.consume_youtube_oauth_state(text)
  TO service_role;
```

## Required regression checks

Run against a disposable local Supabase database before applying the migration to any shared/live project.

1. **First consume:** a valid, unconsumed state returns its metadata and the original verifier exactly once.
2. **Atomic clearing:** immediately after first consume, the stored row has `consumed_at IS NOT NULL` and `code_verifier IS NULL`.
3. **Replay:** a second consume for the same hash returns zero rows and no verifier.
4. **Concurrency:** two simultaneous consumers produce exactly one successful result; the other returns zero rows (or a documented serialization retry), and the stored verifier is null.
5. **Expired state:** an expired state returns zero rows; its verifier is null after cleanup.
6. **Role boundary:** `anon` and `authenticated` cannot execute the function; `service_role` can.
7. **No scope drift:** the function remains `SECURITY DEFINER`, has an empty fixed search path, and does not broaden table or function grants.

## Separate live security findings (not changed here)

- All four Storage buckets were read as private. The `storage.objects` table still has direct `anon` SQL privileges (SELECT/INSERT/UPDATE/DELETE), but there are no `anon` object policies. This is defense-in-depth hardening, not evidence of anonymous object access.
- Public default ACLs still include `anon` grants for objects created by `postgres` and `supabase_admin`. The existing privileged script `supabase/operations/nexus_admin_anon_acl_hardening.sql` is prepared but has not been executed on the live project.
- The two authenticated `SECURITY DEFINER` warnings were inspected: `is_account_deletion_tombstoned()` derives the target only from `auth.uid()`; `transfer_workspace_ownership(text,uuid)` validates the current owner, locks both memberships, requires the target to be an existing admin, and asserts both membership updates. Do not revoke their grants without redesigning their intended user-facing behavior.
- Supabase Auth leaked-password protection remains disabled. This is an owner-controlled Auth setting and was not changed.

## Execution boundary

No live SQL/DDL, OAuth state cleanup, ACL change, Storage change, or Auth setting change was performed. The timestamped migration must be generated through the local Supabase CLI and reviewed/tested in CI. Any live migration or privileged ACL operation requires a separately approved maintenance window.
