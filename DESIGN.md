# NEXUS STUDIO PRO — Design System

> Four selectable NEXUS product themes with materially distinct visual identities and dashboard compositions. All themes share the same underlying data, provenance, workflows, permissions and screen destinations. The approved screen hierarchy is defined in `docs/NEXUS_SCREEN_BLUEPRINT.md`.

## 1. Product intent

NEXUS is a professional, multi-workspace creator intelligence product. Its interface must make account state, content workflows, review gates, publishing permissions, analytics provenance, and operational health understandable at a glance. The visual system must never make sample data look real or imply that a worker, connection, or upload succeeded when it has not been verified.

## 2. Four selectable product themes

The four choices are complete visual systems, not menu-position presets. Each changes palette, accent, card treatment, typography/density, dashboard composition and content emphasis while retaining the same underlying data, provenance, navigation destinations, permissions and workflow behavior.

| Option | Product reference | Visual identity and information emphasis |
|---|---|---|
| A — Spotify | Streaming intelligence | Deep green/black surfaces, vivid green accent, signal-led dashboard and production-queue hierarchy |
| B — Pinterest | Discovery boards | Warm light canvas, red accent, visual trend cards and exploratory pin-board hierarchy |
| C — RunwayML | Creative intelligence console | Near-black technical canvas, silver/neutral accent, dense source provenance and coverage analysis |
| D — Apple | Market overview | Light neutral surfaces, restrained blue accent, spacious summaries and decision-oriented hierarchy |

These are original NEXUS implementations inspired by broad visual principles only; do not copy logos, proprietary assets, fonts or exact page compositions. All eight workspace destinations remain reachable in every theme. Navigation may adapt responsively without collapsing the themes into one visual system.

## 3. Semantic color roles

Each theme defines its own palette for canvas, panels, inset surfaces, borders, text, accent and semantic statuses. Theme-specific accents must remain legible and must not be used as a substitute for explicit status labels.

| Token | Role |
|---|---|
| `--bg` | Workspace canvas |
| `--panel` | Primary card/panel surface |
| `--inset` | Inputs, nested rows, and secondary surfaces |
| `--line` | Quiet separators and card borders |
| `--text` | Primary readable content |
| `--muted` | Secondary labels and metadata |
| `--accent` | User-adjustable action and focus color |
| `--green` | Verified success only |
| `--amber` | Pending, caution, or approval required |
| `--rose` | Error, denied, or blocked state |

Never use color alone to communicate a status; pair it with a label or icon. Never present unknown values as zero or a successful state.

## 4. Typography

- Use Pretendard first for Korean UI, followed by Malgun Gothic and system UI fallbacks.
- Use a compact, high-contrast heading hierarchy; avoid oversized marketing-style hero typography inside the workspace.
- Use tabular numerals for KPIs, counts, percentages, and timestamps so values align during refresh.
- Reserve a system monospace stack for technical identifiers, request IDs, timestamps, and operations metadata.
- Body copy should remain readable at 13–14px or larger; helper text may be smaller only when contrast remains sufficient.

## 5. Components and interaction states

- Cards: one clear surface level, a subtle border, consistent internal spacing, and restrained elevation.
- Primary action: one visually dominant action per region; secondary actions remain quiet.
- Navigation: active state must be obvious, keyboard focus visible, and labels accessible in all layouts.
- Inputs: visible labels, clear focus state, readable placeholder contrast, and explicit validation feedback.
- Status chips: use semantic success/warning/error roles and include text; never infer a status from color.
- Focus: every interactive control receives a visible `:focus-visible` ring.
- Disabled: explain or preserve the reason for a disabled action; do not imply it is loading unless a request is actually in progress.
- Motion: short transitions only; respect `prefers-reduced-motion`.

## 6. Layout and spacing

Use a consistent 4px base spacing rhythm: 4, 8, 12, 16, 24, 32, and 48px. Keep the main content aligned to a predictable reading column, use CSS grid with `minmax(0, 1fr)`, and prevent long Korean labels, emails, and provider identifiers from forcing horizontal overflow.

- Each theme may change dashboard content emphasis, panel order, card geometry, density and chart composition to support its information model. Do not remove required market intelligence, source health, review gates or workflow destinations.

## 7. Responsive behavior

- Desktop: preserve each theme's distinct shell, palette, dashboard composition and information hierarchy.
- Tablet: collapse multi-column content before text or controls become cramped; keep navigation usable.
- Mobile: use a full-width content column, a compact top navigation area, four-column menu grid where appropriate, touch targets around 40–44px, and single-column forms/cards when needed.
- On every navigation change, the destination content starts at the top of the workspace view.
- No horizontal page overflow at 320px; no clipped navigation labels or hidden workspace sections.

## 8. Do / don't

**Do**
- Preserve the four named layouts and their distinct visual identities.
- Keep custom accent selection and server/workspace preference persistence.
- Keep live, empty, unavailable, sample, pending, and error states visibly distinct.
- Use real workspace data only for operational claims and metrics.
- Keep authentication, OAuth, tenant authorization, review approval, and publishing behavior unchanged during visual work.

**Don't**
- Don't reduce the four product themes to navigation-position variants or a single palette.
- Don't copy reference brand logos, proprietary fonts, illustrations, or exact page compositions.
- Don't invent analytics, connection state, queue activity, worker health, or publish success.
- Don't weaken human approval, private-upload defaults, tenant isolation, or permission checks for visual convenience.
- Don't add paid fonts, APIs, packages, or hosted services.

## 9. Acceptance checklist

- [ ] A/B/C/D themes are independently selectable and persist after workspace reload.
- [ ] Spotify, Pinterest, RunwayML and Apple have materially distinct palettes, accent colors, card treatments, typography/density and dashboard/content emphasis.
- [ ] All eight workspace menu destinations work in each layout.
- [ ] Desktop, tablet, and 320px mobile layouts have no clipped content or horizontal page overflow.
- [ ] Keyboard focus and disabled/loading/error states are visible.
- [ ] No visual change alters authentication, OAuth, RLS, tenant scoping, approval, or publishing behavior.
- [ ] Tests and browser interaction checks pass on the exact PR head.
