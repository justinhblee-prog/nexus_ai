# NEXUS STUDIO PRO — UI UX Pro Max Design System

Status: implementation baseline for the menu redesign branch  
Scope: presentation and interaction design only. Preserve existing routes, view IDs, API contracts, authorization, approval gates, and publishing safeguards.

## Product and audience

NEXUS is a professional global content-intelligence and production workspace. The primary journey is trend discovery → topic selection → content production → quality/policy review → human approval → private-by-default publishing → analytics. It is a dense desktop-first work tool, not a marketing landing page.

## Master design decisions

- Visual direction: premium editorial intelligence console; restrained, high-contrast dark surfaces; no generic AI gradient treatment.
- Base palette: background `#050811`, panel `#0B101D`, inset `#060A14`, muted text `#91A0B8`, cool cyan accent `#62C8DF`; semantic success/attention/error states remain distinct.
- Typography: Pretendard with system fallbacks; compact uppercase eyebrow labels; strong page titles; tabular numerals for metrics.
- Geometry: 14–18px surface radii for intelligence and creator views; tighter geometry for operational data surfaces. Borders are subtle and shadows are reserved for primary surfaces.
- Spacing: 8px base rhythm; 12–20px component gaps; larger 24–30px page-level breathing room.
- Controls: minimum 44px interactive targets, visible keyboard focus, disabled states, readable labels and robust wrapping.
- Motion: short state transitions only; respect `prefers-reduced-motion`.
- Responsive checkpoints: 1440px desktop, 1180px compact desktop, 900px tablet, 620px mobile. Avoid squeezed desktop columns; stack intentionally.
- Accessibility: do not encode status by color alone; maintain visible focus, semantic native controls, reflowing text and operable horizontal scrolling.

## Menu-specific composition

### Dashboard — Global Intelligence
Primary focal point is the global trend diffusion/map experience. Keep the map and its live spread signals visually dominant; keep pre-map content lean. Country selection should update the adjacent analytics without replacing or navigating away from the map. KPI strip is secondary; timeline and country comparison are supporting evidence.

### Discovery — Research workspace
Use a compact filter rail followed by a dominant two-column results area. Saved topics are a supporting queue, not equal-weight dashboard cards. Filters must wrap/stack cleanly at tablet and mobile widths.

### Studio — Editing workstation
Use a three-zone editing composition: asset/source rail, central preview + timeline canvas, contextual inspector. The canvas is the dominant region. Keep project controls grouped in the editor header; allow the timeline to scroll horizontally rather than compressing controls.

### Review — Approval decision surface
Make pending work and decision context obvious. Use a readable approval queue with clear item hierarchy and enough space for rationale and policy signals. Approval actions must remain explicit and must never be visually conflated with publish actions.

### Publishing — Distribution control
Lead with channel readiness and publishing policy, then show scheduling as the primary work area. Keep private-by-default and approval constraints visible. Channel connection state must be distinct from scheduled/published state.

### Analytics — Performance intelligence
Lead with the key performance indicators, then give trend comparisons and channel breakdowns sufficient width. Prefer legible chart labels and consistent time windows over decorative chart density.

### Operations — Control room
Use a compact, high-signal operational layout for pipeline, worker state, events and governance. Make blocked/warning/healthy states distinguishable with text and icon/state labels, not color alone.

### Settings — Configuration workspace
Group account/channel, publishing safety, access and AI Studio connection settings into clear sections. Align labels and controls; use one-column settings rows on narrow screens.

## Implementation constraints

- Existing `#view-*` IDs and JavaScript hooks are stable contracts.
- CSS may change composition and responsive behavior; do not silently change business logic or security posture.
- Do not activate workers, change live databases, connect providers, publish content, merge to the release branch, or deploy production as part of this visual pass.
- Vercel deployment remains deferred until all tracks are complete and explicitly approved.

## Pre-delivery review

- [ ] All eight menu layouts retain their existing content and controls.
- [ ] 1440 / 1180 / 900 / 620 / 375px layouts do not create unintended horizontal overflow.
- [ ] Keyboard focus is visible and controls have usable hit areas.
- [ ] Long Korean/English/Japanese labels wrap without clipping.
- [ ] Reduced-motion preference is respected.
- [ ] Dashboard map remains the main focal point and country selection preserves map context.
- [ ] Human approval and private publishing safeguards remain unchanged.
