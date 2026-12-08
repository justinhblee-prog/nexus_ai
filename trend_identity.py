"""Evidence-gated cross-language topic identity normalization.

Only explicit, provenance-backed canonical identifiers can connect localized topic
labels. This module deliberately does not translate, transliterate, or infer identity.
"""
from __future__ import annotations

import re
from typing import Any

from hosted_intelligence import normalize_source_url

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,127}$")
_LANGUAGE_RE = re.compile(r"^[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8})*$")
_ALLOWED_METHODS = frozenset({"curated_alias_registry", "human_verified", "provider_entity_id"})


def normalize_topic_identity(row: dict[str, Any]) -> dict[str, str | None] | None:
    """Return a canonical identity only when its ID, method, language and evidence validate."""
    if not isinstance(row, dict):
        return None
    identity = str(row.get("canonical_topic_id") or "").strip().casefold()
    label = str(row.get("canonical_topic_label") or "").strip()[:240]
    language = str(row.get("canonical_topic_language") or "").strip()
    method = str(row.get("canonical_topic_match_method") or "").strip()
    evidence = str(row.get("canonical_topic_evidence") or "").strip()[:1000]
    evidence_url = normalize_source_url(row.get("canonical_topic_evidence_url"), 2048)
    if evidence_url and not evidence_url.startswith("https://"):
        evidence_url = ""
    if not (
        _ID_RE.fullmatch(identity)
        and label
        and _LANGUAGE_RE.fullmatch(language)
        and method in _ALLOWED_METHODS
        and (method != "provider_entity_id" or ":" in identity)
        and (evidence or evidence_url.startswith("https://"))
    ):
        return None
    return {
        "canonical_topic_id": identity,
        "canonical_topic_label": label,
        "canonical_topic_language": language.lower(),
        "canonical_topic_match_method": method,
        "canonical_topic_evidence": evidence,
        "canonical_topic_evidence_url": evidence_url or None,
    }
