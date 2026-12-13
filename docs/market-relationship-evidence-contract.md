# Cross-market relationship evidence contract

Status: schema and database contract added on 2026-12-13; API reader, ingestion writer, and end-to-end map verification remain pending.

## Purpose

The Global Intelligence map may draw a directional country-to-country arc only when a persisted relationship explicitly documents that relationship. Exact-title overlap, canonical entity identity, chronological order, and co-occurring observations are not propagation evidence.

## Persisted record

Migration: `20261213160000_nexus_public_trend_market_relationships.sql`

Each row records:

- `from_region` and `to_region`: distinct configured market codes.
- `relationship_kind`: `source_link` or `documented_association`.
- `relationship_status`: `observed_relationship`.
- `evidence_observation_ids`: 2–20 distinct IDs from the append-only observation store. A database trigger rejects rows unless at least one referenced observation belongs to each endpoint market.
- `evidence_url`: an HTTP(S) source document that explicitly supports the association.

The table is readable by authenticated users and writable only by `service_role`. The trigger function is not executable by browser roles.

## Writer acceptance rules

A future collector or curator may write a relationship only when the cited source explicitly links the two markets or a documented association. It must not infer direction from first-seen timestamps, rank, title similarity, language similarity, or shared canonical identity. The writer must supply persisted observation IDs from both endpoint markets and a traceable source URL. If those conditions are not met, it must store no relationship.

## Remaining integration

- Add a service-side ingestion/curation writer that validates source documents and persists the relationship records.
- Add a read path to the authenticated Global Intelligence API and expose normalized `relationships` records to the map renderer.
- Add integration coverage proving a valid record draws one arc and missing, malformed, single-market, or unverified evidence draws none.
- Apply the additive migration to live Supabase only after an explicitly approved backup and change window. CI migration replay is not a live deployment.

Until the reader and writer are complete and live evidence exists, the map correctly renders no directional arcs. This migration alone does not make the feature operational.
