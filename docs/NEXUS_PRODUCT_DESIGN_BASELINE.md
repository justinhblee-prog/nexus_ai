# NEXUS STUDIO PRO — Historical Product Design Decisions

> **Archive only.** This document records earlier proposals from 2026-11-27. It is not an implementation specification. The current authoritative contracts are `DESIGN.md` and `docs/NEXUS_SCREEN_BLUEPRINT.md`.

## Decisions retained as history

Earlier product discussions explored four dashboard presentation modes (Intelligence, Creator, Global Analytics, Executive Intelligence) and independently selectable visual themes. These ideas are retained here to explain older screenshots, migrations, and implementation notes.

They are **not active product controls**. Do not implement or restore these presentation modes or brand-inspired theme presets unless a later, explicitly approved product decision supersedes the current design contract.

## Active contract — summary

- One fixed **Editorial Dark Intelligence** visual theme.
- Four A/B/C/D navigation placements: left sidebar, top navigation, compact icon rail, right sidebar.
- Navigation placement changes the location of the navigation dock only. It must not change palette, typography, card treatment, information hierarchy, data, or behavior.
- A custom accent color remains available; it is not a theme switcher.
- All nine workspaces remain available in every navigation layout.
- Preserve real API data, source provenance, tenant isolation, human approval, and private-upload defaults.
- Desktop, tablet, and mobile must expose the same capabilities without horizontal page overflow.

## Historical proposals (not acceptance criteria)

The earlier four presentation modes and visual presets were research concepts, not separate product editions. They must not be treated as current acceptance criteria. Existing database values or CSS selectors retained for backward compatibility do not make those concepts selectable or active.

For current acceptance criteria, see `DESIGN.md` and `docs/NEXUS_SCREEN_BLUEPRINT.md`.
