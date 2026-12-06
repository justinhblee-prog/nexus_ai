# NEXUS STUDIO PRO — Four visual themes

> **Historical reference — not the active theme picker contract.** The active design contract is `DESIGN.md` and `docs/NEXUS_SCREEN_BLUEPRINT.md`: one fixed Editorial Dark Intelligence theme. The four references below remain design research only and are not selectable product themes unless a later approved blueprint explicitly restores them.

This document records the four visual references used by the Workspace Settings theme picker. The existing A/B/C/D workspace layouts remain independent; users can combine any layout with any visual theme.

## Source references

Reference library: [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) (MIT License).

- [Spotify DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/spotify/DESIGN.md)
- [Pinterest DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/pinterest/DESIGN.md)
- [RunwayML DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/runwayml/DESIGN.md)
- [Apple DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/apple/DESIGN.md)

The reference files are design guidance, not bundled brand assets. NEXUS uses its own product identity and components while adapting the documented color roles, typography, surface hierarchy, shape language, and media treatment.

## Theme profiles

| Theme | Core visual language | Base / surface / inset | Default accent |
|---|---|---|---|
| Spotify | Immersive dark, compact content surfaces, pill controls, bold scanning hierarchy | `#121212 / #181818 / #1f1f1f` | `#1ed760` |
| Pinterest | Photography/discovery-first, warm white surfaces, masonry-inspired rounded cards, pill controls | `#ffffff / #ffffff / #f6f6f3` | `#e60023` |
| RunwayML | Cinematic black, media-led presentation, minimal borders and no decorative shadows, tight editorial typography | `#000000 / #1a1a1a / #030303` | `#c9ccd1` (neutral signal; source UI is intentionally low-chroma) |
| Apple | Premium white space, alternating white/pearl surfaces, SF-system typography, restrained capsule actions | `#ffffff / #ffffff / #f5f5f7` | `#0066cc` |

All four themes share semantic status colors and accessible focus indicators. The accent color remains independently editable; choosing a theme starts from its reference accent, and a custom accent can then override it.

## Persistence and compatibility

The current live `workspace_preferences.theme` column has a four-value constraint (`black`, `charcoal`, `navy`, `light`). To avoid requiring a live database migration just to preview or save the four visual styles, the UI maps its descriptive theme keys onto those existing storage values:

- `spotify → navy`
- `pinterest → light`
- `runwayml → black`
- `apple → charcoal`

The UI maps the stored value back to the descriptive key on load. This is an intentional compatibility adapter; it does not change the database schema, live rows, RLS, or Auth. Preferences continue to be scoped by the authenticated user and active workspace.

## Implementation

- Theme selection is independent from the existing A/B/C/D structural layout selector.
- Theme changes preview immediately; **설정 저장** persists the complete appearance settings through the existing authenticated workspace preferences API.
- Workspace switching reloads that workspace's theme and preferences.
- User accent, card style, density, font, and chart settings remain available.
- The theme picker collapses to a single-column layout on narrow mobile widths.
- No external brand logos, proprietary font files, or brand artwork are bundled.

