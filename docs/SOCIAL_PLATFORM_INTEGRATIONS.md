# NEXUS social platform and multi-account integrations

## Product behavior

NEXUS uses one NEXUS user login and one or more workspaces. Each workspace can connect multiple accounts from each supported social provider. Customers do not create developer apps or configure OAuth redirect URIs; NEXUS operates the provider applications centrally and each customer authorizes their own account from the NEXUS account hub.

Social connections and publishing destinations are scoped to the workspace. Provider credentials remain server-side and encrypted. A workspace owner or admin manages connections. Do not expose access or refresh tokens to the browser.

## Current implementation status

| Platform | Account connection | Multiple accounts | Publishing status |
| --- | --- | --- | --- |
| YouTube | Google Web OAuth | Supported by the workspace connection model | Integrated private-upload workflow; final human approval and privacy verification remain required |
| TikTok | Backend OAuth/Creator Inbox capability retained but dormant in the current product UI | Not exposed in the current YouTube-only workspace UI | Not available to users in this release. The UI hides TikTok account connection and Creator Inbox controls; no TikTok inbox loader is invoked. Backend capability code remains isolated for a later, explicitly approved product release. |
| Instagram | Not enabled | Schema/catalog prepared | Planned; Meta app and Instagram publishing permissions required |
| Facebook | Not enabled | Schema/catalog prepared | Planned; Meta Page and Reels permissions required |
| LinkedIn | Not enabled | Schema/catalog prepared | Planned; LinkedIn app and posting permissions required |

The provider catalogue must never mark a provider connectable unless its server-side OAuth adapter is implemented and the required environment variables are present. A connected account does not imply that the corresponding publishing API has been approved.

### Current release surface (2026-12-15)

The current NEXUS workspace release exposes YouTube account connection and publishing only. TikTok Creator Inbox implementation remains in the repository as dormant backend capability, but TikTok account connection, inbox review, and transfer controls are hidden and are not automatically loaded by the workspace UI. Do not describe TikTok as a currently available customer workflow until the product owner explicitly re-enables it and its separate provider-approval gates are satisfied.

### TikTok Creator Inbox delivery boundary

The hosted creator-inbox path is a synchronous, owner/admin-initiated API action after the user reviews the exact approved TikTok variant, opens a fresh private preview, and explicitly confirms each transfer. The server revalidates the content/destination digest, creator role, approved job/variant, connected destination and \`video.upload\` grant; it resolves the encrypted provider credential, creates a short-lived signed media URL under the configured verified prefix, reserves the durable delivery record and provider budget, then initializes \`PULL_FROM_URL\`. The UI exposes delivery history and owner/admin status reconciliation.

This is **not** an automatically running render-worker, queue dispatcher, scheduled publisher, or public-posting path. The provider must approve the NEXUS app for Content Posting API \`video.upload\`; the creator must explicitly grant that scope. Operator configuration must remain disabled until the app approval, verified media URL prefix, Preview environment, tenant isolation, and provider end-to-end checks are confirmed. Direct Post (\`video.publish\`) is a separate permission and implementation and remains disabled. Inbox delivery only sends the video to the creator's TikTok inbox; the creator must finish editing and publish in TikTok.

The older local \`FILE_UPLOAD\` adapter remains an isolated capability. The hosted user flow uses verified-prefix \`PULL_FROM_URL\`; do not wire a server-hosted file into the local-file upload path.

**Important distinction for the 30-output planner:** its five platform IDs are editorial/rendering profiles, not five live publishing destinations. YouTube private upload is integrated; TikTok has an explicit user-triggered inbox-transfer route but no automated worker; Instagram, Facebook, and LinkedIn remain local adaptation/render profiles and are not connectable. The planner and local benchmark must not be interpreted as evidence that six outputs can be delivered to each provider.

TikTok Upload API limits each user access token to six inbox-init requests per minute and at most five pending inbox shares within a rolling 24-hour period. NEXUS also maintains its own durable per-account initialization and status-poll budgets. Therefore the target of 30 daily outputs must never be translated into 30 TikTok inbox deliveries for one creator. Unknown outcomes remain quarantined and are not blindly retried.

## TikTok operator setup (Preview first)

1. In TikTok for Developers, create one NEXUS application and enable Login Kit for Web and the Content Posting API.
2. Obtain Content Posting API approval for \`video.upload\`. Direct Post approval for \`video.publish\` is not required for the inbox-only workflow and must not be requested as a substitute.
3. Register the Preview callback URI currently configured for the NEXUS Preview deployment in the app's Web redirect URI list. Confirm the exact current Preview origin before changing provider settings; do not rely on an old deployment alias.
4. In the NEXUS Preview environment only, configure:
   - \`NEXUS_TIKTOK_CLIENT_KEY\`
   - \`NEXUS_TIKTOK_CLIENT_SECRET\`
   - \`NEXUS_TIKTOK_OAUTH_REDIRECT_URI\`
   - \`NEXUS_HOSTED_APP_URL\`
   - \`NEXUS_TIKTOK_INBOX_UPLOAD_ENABLED=true\` only after app approval and scope review
   - \`NEXUS_TIKTOK_VERIFIED_MEDIA_URL_PREFIX\` with the exact verified Supabase Storage signed-URL prefix
5. Keep the client secret in Vercel's encrypted environment-variable store. Never commit it or paste it into chat.
6. Test with an owner/admin account and a creator account that explicitly grants \`video.upload\`. Keep all worker/scheduled publishing switches disabled.

The daily production planner targets 30 outputs across five editorial profiles (six per profile), with the original/adaptation mix calculated dynamically. YouTube \`videos.insert\` has a default 100-calls-per-day upload bucket per API project, subject to other quota use; see [YouTube videos.insert quota](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert). TikTok status polling has its own provider limit of 30 requests per user access token per minute. Neither quota establishes that a provider account is connected or that an upload is approved.

## TikTok creator-consent and app-review gates

The Content Posting API must be treated as a creator-facing product capability, not an internal account uploader. The product direction is a broadly available creator SaaS; do not position the integration as a private utility for accounts managed by NEXUS operators or a narrow internal team. Keep original creator-authored material and meaningful user-directed adaptations as the supported workflow; do not copy arbitrary third-party platform content into TikTok.

Before any future TikTok transfer, the UI must identify the destination creator account, show a preview, allow editing of title/description/hashtags, and obtain explicit per-transfer consent. The hosted path now implements these checks for the owner/admin-triggered inbox transfer. Do not add NEXUS promotional logos, watermarks, links, or promotional text to TikTok media. Clearly explain that inbox delivery is not publication and the creator must complete the post in TikTok. Use the provider status endpoint or webhooks to communicate processing and final outcomes; current reconciliation is user-triggered, not a scheduled poller.

Before enabling any broader posting experience, fetch current creator information and honor provider eligibility and maximum video duration. If Direct Post is ever proposed, it requires a separate \`video.publish\` approval and its own UX compliance work: manually selected privacy with no default, creator-controlled comment/duet/stitch options, commercial-content disclosure, required declarations, and audit status restrictions. Direct Post remains disabled.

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
- Keep TikTok worker/scheduled dispatch disabled until provider end-to-end tests, durable status reconciliation, rate-budget monitoring, and operational recovery are validated.
- Do not enable public publishing or scheduled posting until provider permissions, audit requirements, rate limits, privacy settings, and rollback behavior are verified.
- Do not apply repository Supabase migrations to the live project as part of Preview development. Keep them in the Draft PR until the migration review gate is explicitly passed.
