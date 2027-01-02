-- NEXUS workspace API key reveal (owner/admin re-view & copy)
--
-- Settings > 외부 워처·비서 API 키 used to show a newly issued nxk_... key once
-- and then only its hash/prefix. This migration adds an ENCRYPTED copy of the
-- key so an owner/admin can reveal and copy it again from the API keys card.
--
--   * key_hash (SHA-256) stays the only value used to authenticate X-Api-Key
--     requests; no RPC or table policy changes here.
--   * encrypted_key holds AES-256-GCM ciphertext produced by the API server
--     (token_vault.encrypt_workspace_api_key, AAD
--     "nexus:workspace_api_key:reveal:<version>") with the server-only
--     NEXUS_TOKEN_ENCRYPTION_KEY / keyring. The encryption key never lives in
--     the database, so the ciphertext column alone cannot recover a key.
--   * encrypted_key_version is the token-vault key version needed to decrypt
--     (same rotation model as youtube_connections).
--   * Both columns are NULL for keys issued before this migration. Those keys
--     keep working for authentication, are reported as can_reveal=false and are
--     shown as "이전 발급 키 (재발급 시 다시 보기 가능)"; revoking and re-issuing
--     produces a revealable key.
--   * The authenticated role may read/insert only these two columns (RLS still
--     limits rows to workspace owner/admin, and the API server never returns the
--     ciphertext). key_hash stays insert-only.
--   * Additive only: no existing column, policy, grant or RPC is dropped or
--     rewritten. Safe to apply before or after the application deploy.
--
-- Repository-only until separately approved for live application.

ALTER TABLE public.workspace_api_keys
  ADD COLUMN IF NOT EXISTS encrypted_key text,
  ADD COLUMN IF NOT EXISTS encrypted_key_version text;

ALTER TABLE public.workspace_api_keys
  DROP CONSTRAINT IF EXISTS workspace_api_keys_encrypted_key_check;
ALTER TABLE public.workspace_api_keys
  ADD CONSTRAINT workspace_api_keys_encrypted_key_check
  CHECK (
    (encrypted_key IS NULL AND encrypted_key_version IS NULL)
    OR (
      -- PostgreSQL regex repetition bounds are capped at 255 (a bound such as
      -- 58..8192 is rejected at evaluation time with SQLSTATE 2201B), so the
      -- hex shape is checked by regex and the 58..8192 length by length().
      encrypted_key ~ '^[0-9a-f]+$'
      AND length(encrypted_key) BETWEEN 58 AND 8192
      AND encrypted_key_version ~ '^[A-Za-z0-9_-]{1,32}$'
    )
  );

GRANT SELECT (encrypted_key, encrypted_key_version)
  ON TABLE public.workspace_api_keys TO authenticated;
GRANT INSERT (encrypted_key, encrypted_key_version)
  ON TABLE public.workspace_api_keys TO authenticated;

COMMENT ON COLUMN public.workspace_api_keys.encrypted_key IS
  'AES-256-GCM ciphertext of the nxk_ key for the owner/admin reveal endpoint; NULL for keys issued before 2027-01-02.';
COMMENT ON COLUMN public.workspace_api_keys.encrypted_key_version IS
  'NEXUS token-vault key version used for encrypted_key; NULL when encrypted_key is NULL.';
