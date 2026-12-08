# NEXUS STUDIO PRO — Visual Theme Selector

Status: active implementation specification for the authenticated NEXUS workspace.

The header exposes four selectable visual profiles, based on the user's requested references in VoltAgent/awesome-design-md. The four themes are independent of the A/B/C/D navigation-placement selector.

## Source references

Reference library: [VoltAgent/awesome-design-md](https://github.com/VoltAgent/awesome-design-md) (MIT License).

- [Spotify DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/spotify/DESIGN.md)
- [Pinterest DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/pinterest/DESIGN.md)
- [RunwayML DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/runwayml/DESIGN.md)
- [Apple DESIGN.md](https://github.com/VoltAgent/awesome-design-md/blob/main/design-md/apple/DESIGN.md)

Use these as visual-language references for color roles, typography, surface hierarchy, shape language, and media treatment. NEXUS uses its own components and assets; do not copy brand logos, proprietary fonts, illustrations, or exact page compositions.

## Selectable profiles

| Theme | Visual language | Accent reference |
|---|---|---|
| Spotify | Immersive dark, compact surfaces, pill controls | `#1ed760` |
| Pinterest | Photography/discovery-first, warm white surfaces | `#e60023` |
| RunwayML | Cinematic black, media-led, minimal borders | `#c9ccd1` |
| Apple | Premium white space, restrained capsule actions | `#0066cc` |

## Behavior and persistence

- The authenticated workspace header provides the four-way theme selector.
- Theme choice is stored in the user's workspace preferences and restored after reload/sign-in.
- Existing database enum values are reused: Spotify → `navy`, Pinterest → `light`, RunwayML → `black`, Apple → `charcoal`. No database migration is required.
- Legacy `aurora` and `editorial_dark` values fall back safely to Spotify.
- A/B/C/D controls change navigation placement only. They must preserve the selected visual theme.
- The theme choice does not alter authentication, OAuth, tenant isolation, approval, analytics provenance, or publishing policy.

See `DESIGN.md` and `docs/NEXUS_SCREEN_BLUEPRINT.md` for the overall product and screen contracts.
