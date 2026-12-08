# NEXUS STUDIO PRO — Archived Visual Theme Research

> **Historical reference only — not an active theme picker contract.** The active design contract is `DESIGN.md` and `docs/NEXUS_SCREEN_BLUEPRINT.md`: one fixed Editorial Dark Intelligence theme. The profiles below are research references and must not be exposed as selectable NEXUS themes.

## Source references

Reference library: [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) (MIT License).

- [Spotify DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/spotify/DESIGN.md)
- [Pinterest DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/pinterest/DESIGN.md)
- [RunwayML DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/runwayml/DESIGN.md)
- [Apple DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/apple/DESIGN.md)

These were inspiration references for studying color roles, typography, surface hierarchy, shape language, and media treatment. NEXUS does not bundle the brands' logos, proprietary fonts, or artwork.

## Archived profiles

| Research reference | Historical visual language | Historical accent |
|---|---|---|
| Spotify | Immersive dark, compact surfaces, pill controls | `#1ed760` |
| Pinterest | Photography/discovery-first, warm white surfaces | `#e60023` |
| RunwayML | Cinematic black, media-led, minimal borders | `#c9ccd1` |
| Apple | Premium white space, restrained capsule actions | `#0066cc` |

These values are documentation only. They are not supported user-selectable themes and must not be wired into `data-theme`, workspace preferences, or theme-picker controls.

## Current implementation contract

- Editorial Dark Intelligence is the only visual theme.
- A/B/C/D change navigation placement only; all share the same palette, typography, card treatment, information hierarchy, data, and behavior.
- A custom accent color is allowed independently of navigation placement.
- Legacy database enum values and old CSS selectors may remain temporarily for compatibility, but the UI must always resolve to the approved fixed theme.
- No live database migration is justified solely to remove archived design research.

See `DESIGN.md` and `docs/NEXUS_SCREEN_BLUEPRINT.md` for authoritative tokens and acceptance criteria.
