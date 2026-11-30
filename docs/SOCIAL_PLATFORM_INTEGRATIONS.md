# NEXUS social platform and multi-account integrations

## Product behavior

NEXUS uses one NEXUS user login and one or more workspaces. Each workspace can connect multiple accounts from each supported social provider. Customers do not create developer apps or configure OAuth redirect URIs; NEXUS operates the provider applications centrally and each customer authorizes their own account from the NEXUS account hub.

Social connections and publishing destinations are scoped to the workspace. Provider credentials remain server-side and encrypted. A workspace owner or admin manages connections. Do not expose access or refresh tokens to the browser.

## Current implementation status

| Platform | Account connection | Multiple accounts | Publishing status |
| --- | --- | --- | --- |
| YouTube | Google Web OAuth | Supported by the workspace connection model | Existing private-upload workflow; final human approval remains required |
| TikTok | TikTok Login Kit Web OAuth v2 | Supported by the workspace connection model | Isolated creator-inbox adapters support local `FILE_UPLOAD` and verified-prefix hosted `PULL_FROM_URL`; neither is integrated into the approved-variant worker. Not Direct Post or worker-ready |
| Instagram | Not enabled | Schema/catalog prepared | Planned; Meta app and Instagram publishing permissions required |
| Facebook | Not enabled | Schema/catalog prepared | Planned; Meta Page and Reels permissions required |
| LinkedIn | Not enabled | Schema/catalog prepared | Planned; LinkedIn app and posting permissions required |

The provider catalogue must never mark a provider connectable unless its server-side OAuth adapter is implemented and the required environment variables are present. A connected account does not imply that the corresponding publishing API has been approved.

**Important distinction for the 30-output planner:** its five platform IDs are editorial/rendering profiles, not five live publishing destinations. At this revision, only YouTube account connection/private upload is fully integrated; TikTok account connection is available when configured, and its isolated inbox adapters support both local `FILE_UPLOAD` and hosted `PULL_FROM_URL` initialization, but neither is worker-integrated. Instagram, Facebook, and LinkedIn are local adaptation/render profiles only and remain non-connectable. The planner and local benchmark must not be interpreted as evidence that six outputs can be delivered to each provider.

TikTok Upload API also has provider-side per-user limits: no more than 6 upload-init requests per minute and at most 5 pending inbox shares within a rolling 24-hour period. Therefore the NEXUS target of 30 daily outputs must never be translated into 30 TikTok inbox deliveries for one creator. Any future dispatcher must enforce a per-user rolling pending-share budget, reconcile provider status/webhooks, and stop safely when the provider reports the pending-share limit.

## TikTok operator setup (Preview first)

1. In TikTok for Developers, create one NEXUS application and enable Login Kit for Web.
2. Register this exact Preview redirect URI in the app's Web redirect URI list:

   `https://neural-network-q96u86958-justinhblee-9540.vercel.app/api/hosted/tiktok/callback`

3. In Vercel, set these variables for the NEXUS Preview project/branch only:
   - `NEXUS_TIKTOK_CLIENT_KEY`
   - `NEXUS_TIKTOK_CLIENT_SECRET`
   - `NEXUS_TIKTOK_OAUTH_REDIRECT_URI` = the exact URI above
   - `NEXUS_HOSTED_APP_URL` = `https://neural-network-git-feat-nexus-user-onbo-509390-justinhblee-9540.vercel.app`
4. Keep the client secret in Vercel's encrypted environment-variable store. Never commit it or paste it into chat.
5. Test with an owner/admin account. The NEXUS UI should change TikTok from “운영자 설정 필요” to “연결 가능”; then the owner/admin can add more than one TikTok account to the same workspace.

The daily production planner currently targets 30 outputs across five catalogued destinations (six per destination), with the original/adaptation mix calculated dynamically. YouTube `videos.insert` has a default 100-calls-per-day upload bucket per API project, so a 30-upload target fits that bucket when other uploads do not consume it; see [YouTube videos.insert quota](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert). TikTok OAuth requests only `user.info.basic` by default. The optional `NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED=true` flag adds the `video.upload` scope only after the NEXUS developer app has Content Posting API approval. The isolated inbox adapters can transfer a local MP4 with `FILE_UPLOAD` or initialize a hosted-media pull with `PULL_FROM_URL` only when the media URL matches an explicitly configured HTTPS verified-domain/path prefix. The hosted adapter validates origin and path boundaries, disables redirects, and fails closed if the `video.upload` scope or `publish_id` is missing. An isolated status-fetch client now parses TikTok's `PROCESSING_UPLOAD`, `PROCESSING_DOWNLOAD`, `SEND_TO_USER_INBOX`, `PUBLISH_COMPLETE`, and `FAILED` states without assuming an inbox notification is a public post; TikTok's status endpoint is limited to 30 requests per user access token per minute. These adapters are not connected to the hosted approved-variant worker: token retrieval, durable publish-id persistence, per-user upload-init and pending-share budgets, provider status/webhook reconciliation, and uncertain-outcome quarantine must be completed before enabling delivery. Neither adapter publishes publicly; the creator must finish the post in TikTok. TikTok also limits each user access token to six inbox-init requests per minute and allows at most five pending inbox shares within 24 hours; this is a provider-enforced pending-share cap, not a fixed daily upload quota; completing or clearing drafts may allow subsequent uploads. Direct Post remains disabled and requires separate `video.publish` approval, a dedicated adapter, and the NEXUS human approval gate.

## TikTok creator-consent and app-review gates

The Content Posting API must be treated as a creator-facing product capability, not an internal account uploader. The product direction is a broadly available creator SaaS; do not position the integration as a private utility for accounts managed by NEXUS operators or a narrow internal team. Keep original creator-authored material and meaningful user-directed adaptations as the supported workflow; do not copy arbitrary third-party platform content into TikTok.

Before any future TikTok transfer, the UI must identify the destination creator account, show a preview, allow editing of title/description/hashtags, and obtain explicit per-transfer consent. Do not add NEXUS promotional logos, watermarks, links, or promotional text to TikTok media. Clearly explain that inbox delivery is not publication and the creator must complete the post in TikTok. Use the provider status endpoint or webhooks to communicate processing and final outcomes.

Before enabling any broader posting experience, fetch current creator information and honor provider eligibility and maximum video duration. If Direct Post is ever proposed, it requires a separate `video.publish` approval and its own UX compliance work: manually selected privacy with no default, creator-controlled comment/duet/stitch options, commercial-content disclosure, required declarations, and audit status restrictions. Direct Post remains disabled.

These are release gates, not claims that the current inbox adapter already implements the required UX. The hosted adapter and status client remain isolated and unavailable to the production worker until consent capture, token/scope handling, durable state, rate budgets, webhook/poll reconciliation, and app review are complete.

## Customer experience

1. Sign up or log in to NEXUS once.
2. Open the workspace's **멀티 플랫폼 계정 관리** section.
3. Choose a platform and select **계정 추가**.
4. Sign in to that provider and grant the requested permissions.
5. Repeat to add additional accounts. The customer never opens Google Cloud Console, TikTok for Developers, Meta Developer Console, or LinkedIn Developer Portal.

## Production rollout gates

- Choose and verify the permanent customer-facing domain before registering production OAuth redirect URIs.
- Register the production callback separately with each provider and configure Production environment variables only after explicit production approval.
- Complete provider app review, tenant-isolation tests, token refresh/revocation tests, and platform-specific private/draft publishing tests.
- Do not enable public publishing or scheduled posting until provider permissions, audit requirements, rate limits, privacy settings, and rollback behavior are verified.
- Do not apply the new Supabase migration to the live project as part of Preview development. Keep it in the Draft PR until the migration review gate is explicitly passed.
