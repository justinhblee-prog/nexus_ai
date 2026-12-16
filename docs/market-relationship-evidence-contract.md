# Cross-market relationship evidence contract

Status: schema, authenticated API reader, map renderer, and dry-run/manual curation writer implemented on 2026-12-13. Live evidence records and live migration remain pending explicit approval.

## Purpose

The Global Intelligence map may draw a directional country-to-country arc only when a persisted relationship explicitly documents that relationship. Exact-title overlap, canonical entity identity, chronological order, and co-occurring observations are not propagation evidence.

## Persisted record

Migration: `20261213160000_nexus_public_trend_market_relationships.sql`

Each row records distinct configured markets, a supported relationship kind, 2–20 distinct observation UUIDs, an HTTPS source document, and the human reviewer plus substantive review note. The reviewer attestation is retained as an audit record rather than discarded after validation. A database trigger verifies that the referenced append-only observations include both endpoint markets. Browser roles cannot write.

## Manual curation writer

Run `python scripts/curate_market_relationship.py candidate.json` for validation and a dry-run preview. This makes no network request and performs no database write.

A candidate must include:
- `explicit_relationship_confirmed: true`, attesting that a human reviewer read the cited document and confirmed that it explicitly links the two markets;
- reviewer identity and a substantive review note;
- distinct configured `from_region` and `to_region`;
- `source_link` or `documented_association`;
- 2–20 distinct persisted observation UUIDs, including at least one observation from each market (the database trigger is authoritative);
- an HTTPS evidence URL.

Only an operator who has explicitly authorized the live write may pass `--apply`, with `NEXUS_SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` set in the environment. The writer does not activate a worker, schedule collection, infer relationships, or expose the service key to browser code. It intentionally does not fetch or judge the source document automatically; human review is required.

## Map rendering

The authenticated intelligence API exposes only validated persisted rows. The map draws an arc only for an explicit relationship with both endpoint markets, supported kind/status, and evidence IDs. The selected trend detail panel separately discloses observed market overlap and chronology; neither is represented as propagation causality. No rows means no arcs.

## Deployment boundary

The migration has passed isolated local Supabase replay and lint. It has not been applied to live Supabase. No live records have been inserted. Apply the additive migration only after an explicitly approved backup and change window.
