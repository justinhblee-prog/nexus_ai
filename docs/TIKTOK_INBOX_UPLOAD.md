# TikTok creator-inbox video upload

This adapter implements TikTok Content Posting API's **Upload Content** path:
`POST /v2/post/publish/inbox/video/init/` followed by chunked media transfer to the returned upload URL.

It deliberately does **not** call Direct Post (`/v2/post/publish/video/init/`) and never makes a video public. The returned state is `uploaded_to_inbox`; the creator must open TikTok's inbox notification, finish editing, and manually complete the post.

## Required external approval

- The NEXUS developer application must have the Content Posting API product and approval for `video.upload`.
- The individual creator must authorize the `video.upload` scope.
- The existing TikTok Login Kit account connection requests only `user.info.basic`; this adapter is not enabled through that existing connection by default.
- Keep the platform catalog's publish readiness disabled until scope authorization, account-token persistence, tenant-scoped job routing, audit records, and end-to-end provider tests are completed.

## Safety behavior

- Requires an explicit `video.upload` grant passed by the caller.
- Requires `owner_consent=true` for each individual transfer; the default is deny and the request is rejected before network access without it.
- Accepts MP4 files up to TikTok's documented 4 GB maximum and enforces the 1,000-chunk provider limit.
- Sends files up to 64 MiB in one whole-file request. Larger files use sequential 5–64 MiB chunks, with the trailing remainder merged into the final chunk as required by TikTok.
- Accepts only HTTPS upload URLs returned from `open-upload.tiktokapis.com`.
- Returns `requires_creator_action=true` and `publicly_published=false`.
- TikTok limits each user access token to six inbox-init requests per minute and allows at most five pending inbox shares per user within a 24-hour period; this external quota can prevent 30/day delivery to one TikTok account.
- Does not persist credentials, schedule posts, retry uncertain transfers, or publish content.

Official provider references:
- [Upload video to creator inbox](https://developers.tiktok.com/docs/en/content-posting-api-reference-upload-video)
- [Upload content guide](https://developers.tiktok.com/docs/en/content-posting-api-get-started-upload-content)
- [Media transfer guide](https://developers.tiktok.com/docs/en/content-posting-api-media-transfer-guide)
