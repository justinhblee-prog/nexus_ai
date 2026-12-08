# NEXUS STUDIO PRO — Approved Screen Blueprint

Status: implementation baseline for the existing NEXUS STUDIO PRO workspace.
Repository: `justinhblee-prog/nexus_ai`.
Selectable visual references: **Spotify · Pinterest · RunwayML · Apple** (independent of A/B/C/D navigation placement).

## Non-negotiable visual rule

Expose four selectable visual themes in the authenticated workspace header: Spotify, Pinterest, RunwayML, and Apple. Each uses an original NEXUS visual treatment informed by its reference profile, without copying brand artwork, logos, or proprietary fonts. Keep Pretendard as the first Korean UI font and preserve restrained typography, precise data hierarchy, and no oversized marketing hero. The four A/B/C/D layout variants may move the navigation only (left sidebar, top navigation, icon rail, right sidebar); switching layouts must preserve the currently selected theme, content hierarchy, and data. Desktop and mobile must expose the same destinations and capabilities.

## Navigation and screen hierarchy

1. **Global Intelligence — Dashboard**
   - Global overview: configured countries/markets, countries with fresh observations, signal count, active sources, last successful collection time.
   - World/country coverage map or coverage matrix with explicit states: observed, scanned with no signals, source failed, not configured.
   - Global trend leaders only when a comparable, defensible cross-market metric exists. Otherwise show source-local ranks and explicitly say no global rank is available.
   - Country comparison: country-by-country signal volume, category mix, source coverage, freshness and measured growth.
   - Cross-country common trends, emerging trends by region, and trends unique to one market.
   - Category intelligence: category interest by country, market count, source count and time-window change.
   - Time-series and momentum: show only stored observations; distinguish missing history from zero growth.
   - Source reliability/freshness and collection failures.
   - Content opportunity signals and a direct action to open the selected topic in Studio.
   - Production queue, review backlog, channel health and recent performance remain secondary dashboard panels, below market intelligence.

2. **Country & Trend Discovery**
   - Country selector covering the configured country registry, with an all-countries view.
   - Filters: country/region, category, keyword, source, time window, growth/momentum, freshness.
   - Country detail: top trends, rising/falling trends where comparable history exists, category distribution, source mix, observation history.
   - Cross-country comparison and common/unique trend comparison.
   - Every trend shows its source, native source metric, source-local rank, observed time, history and stale/error state.
   - Actions: save to topic queue or transfer directly to Studio with country, category and source provenance.

3. **Content Planning**
   - Dedicated topic and idea queue for trends saved from Discovery and manually entered concepts.
   - Preserve country, category, source, observed time and approval provenance when a trend becomes a planning item.
   - Prioritize, group and prepare selected topics for production; show planned, ready, blocked and archived states without inventing scores.
   - Transfer a selected planning item into AI Content Studio with its complete source context.
   - Keep planning and prioritization separate from the global market-intelligence dashboard.

4. **AI Content Studio**
   - Selected trend/topic brief with source provenance, target country and target language.
   - AI-generated source concept, hook, script, scene/storyboard plan, visual direction, voice, captions and platform variants.
   - Editable script and reorderable scenes; live 9:16 storyboard preview; voice sample preview; language and caption controls.
   - Render settings, generated asset preview, project/job history and quality-check results.
   - Automatic source-video and creative-asset generation is part of the workflow; do not require the user to supply a source video.
   - Daily production planning and automated batch creation belong here, not on the global intelligence landing screen.

5. **Review & Approval Center**
   - Rendered media preview, script, storyboard, subtitles, platform-specific variants and QA results.
   - Review queue with pending/approved/rejected/revision-required states, reviewer, timestamps and audit history.
   - Side-by-side original and platform adaptation review.
   - Final human approval is mandatory before any upload or public publishing.

6. **Publishing & Account Center**
   - Connected platforms/accounts, channel status, scopes/consent and connection health.
   - Approved content, private-upload defaults, schedule, delivery status, retries and provider errors.
   - Clearly distinguish supported, connected, approval-required and unavailable provider capabilities.
   - No public posting without explicit final human approval.

7. **Performance & Revenue Analytics**
   - Views, watch time/retention, engagement, subscribers/followers, net audience change, content performance and platform comparison.
   - Country, language, category, campaign and time-window breakdowns.
   - Revenue/monetization metrics only where a connected provider supplies real data; otherwise show an explicit unavailable state.
   - Feed measured performance back into content opportunity analysis without fabricating attribution.

8. **Operations & Automation**
   - Queue depth, render workers, trend collection jobs, source health, schedules, retries, failures and latency.
   - Automation configuration, run history, audit events and operational alerts.
   - Show configured state separately from observed process health.

9. **Workspace Settings**
   - Workspace members and roles, account/security, integrations, notifications and retention.
   - Independent visual theme selection (Spotify, Pinterest, RunwayML, Apple) and navigation layout placement preference; persist both across sessions and devices.
   - Workspace preferences persist across sessions and devices.

## Data and honesty rules

- A country is not “covered” merely because it appears in a static list. Coverage is derived from the configured source registry and actual scan/observation outcomes.
- Never call four markets “worldwide”. Show the configured-country denominator and observed-country numerator.
- Never fabricate worldwide rankings by adding source-local ranks or incomparable source metrics.
- Do not display missing history as zero growth. Use “history insufficient”.
- Failed sources remain visible as stale/failed; do not silently reuse old data as current.
- Sample/demo data must be explicitly labeled and visually distinct from live workspace data.
- Each displayed metric must expose its source, unit, period and last-updated time where available.

## Workflow

Global Intelligence → Country/Trend Discovery → Content Planning → AI Content Studio → generate source assets and render → Review & Approval → Publishing → Performance & Revenue Analytics → feedback into Intelligence.

## Acceptance criteria

- All four visual themes are selectable and persist across sessions.
- Changing A/B/C/D changes navigation placement only and preserves the selected visual theme.
- Every screen above is represented in the authenticated workspace navigation/content hierarchy, including the dedicated Content Planning workspace.
- Global/country analysis is data-backed and distinguishes unavailable, stale, empty and successful states.
- Selecting a trend transfers its topic and provenance into Studio.
- Studio can generate original source visuals/assets without user-supplied source footage.
- Review is human-gated; publishing remains private/approval-gated.
- Desktop, tablet and mobile layouts remain usable without horizontal overflow.
- Existing authentication, OAuth, tenant isolation, RLS, role checks and publishing safeguards remain unchanged.


## Current market-data scope and display rules

- The first integrated market registry configures 46 country/market locales. It is broad global coverage, not a claim that every country in the world is covered.
- Display configured-market count separately from markets with observed signals. Show the full configured-market coverage list by default, including observed, scanned-with-no-signals, source-failed, and not-observed states.
- A market absent from the latest successful scan is not a zero-trend market. Missing history is unavailable, not 0% growth.
- Preserve each source's native score and source-local rank. Do not combine unlike platform metrics into a global popularity rank. Global ranking remains unavailable until comparable measurements exist.
- Global timelines report persisted observation volume, market count, and source count only; they are not synthetic popularity scores.
