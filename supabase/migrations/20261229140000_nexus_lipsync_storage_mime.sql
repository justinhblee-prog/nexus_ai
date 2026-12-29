-- Lip-sync results are uploaded as video/mp4 and application/x-subrip (.srt) into the private nexus-shorts bucket.
-- The bucket only allowed video/mp4, image/png, image/jpeg, audio/mpeg and audio/wav, so the subtitle upload was refused
-- by Supabase Storage with HTTP 400. This adds the one missing type; nothing else about the bucket changes
-- (stays private, same size limit, other allowed types untouched). A bucket with no mime restriction stays unrestricted.
UPDATE storage.buckets
SET allowed_mime_types = CASE
  WHEN allowed_mime_types IS NULL THEN NULL
  WHEN 'application/x-subrip' = ANY (allowed_mime_types) THEN allowed_mime_types
  ELSE array_append(allowed_mime_types, 'application/x-subrip')
END
WHERE id = 'nexus-shorts';
