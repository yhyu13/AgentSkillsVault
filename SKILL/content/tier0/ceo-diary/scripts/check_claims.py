#!/usr/bin/env python3
"""Check the structure and version-specific anchors in a CEO Diary episode packet."""

import argparse
from datetime import date
import json
import math
from pathlib import Path
from urllib.parse import urlparse


MEDIA_TYPES = {"episode", "chapters", "transcript"}
SOURCE_ANCHORS = {
    "episode": {"timestamp", "chapter"},
    "chapters": {"chapter"},
    "transcript": {"timestamp", "text"},
    "study": {"publication"},
    "commission": {"publication"},
    "fact_check": {"publication"},
}
SOURCE_REQUIREMENTS = {
    "reported": {"episode", "transcript"},
    "chapter_heading": {"episode", "chapters"},
    "consensus": {"commission"},
    "observational": {"study", "fact_check"},
    "experimental": {"study", "fact_check"},
    "editorial": set(SOURCE_ANCHORS),
}


def require_text(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path} must contain text")
    return value


def require_object(value, path):
    if not isinstance(value, dict):
        raise ValueError(f"{path} must be an object")
    return value


def finite_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def validate_sources(value):
    sources = require_object(value, "sources")
    for name, value in sources.items():
        require_text(name, "source ID")
        label = f"sources.{name}"
        source = require_object(value, label)
        source_type = require_text(source.get("type"), f"{label}.type")
        if source_type not in SOURCE_ANCHORS:
            raise ValueError(f"{label}.type is unknown")
        if source_type in MEDIA_TYPES:
            require_text(source.get("version"), f"{label}.version")
        if "url" in source or source_type not in MEDIA_TYPES:
            url = urlparse(require_text(source.get("url"), f"{label}.url"))
            if url.scheme not in {"https", "http"} or not url.hostname or url.username or url.password:
                raise ValueError(f"{label}.url must be a web URL without credentials")
        if "duration_seconds" in source:
            duration = source["duration_seconds"]
            if source_type not in MEDIA_TYPES:
                raise ValueError(f"{label} attaches media duration to a publication")
            if not finite_number(duration) or duration <= 0:
                raise ValueError(f"{label}.duration_seconds must be positive")
    return sources


def validate_anchor(value, sources, claim_id):
    anchor = require_object(value, f"{claim_id}.anchor")
    name = require_text(anchor.get("source"), f"{claim_id}.anchor.source")
    if name not in sources:
        raise ValueError(f"{claim_id} references unknown source {name}")
    source = sources[name]
    kind = require_text(anchor.get("kind"), f"{claim_id}.anchor.kind")
    if kind not in SOURCE_ANCHORS[source["type"]]:
        raise ValueError(f"{claim_id} cannot use a {kind} anchor with {name}")
    require_text(anchor.get("locator"), f"{claim_id}.anchor.locator")
    has_time = "time_seconds" in anchor
    if kind == "timestamp" and not has_time:
        raise ValueError(f"{claim_id} timestamp anchor needs time_seconds")
    if has_time:
        if kind not in {"timestamp", "chapter"}:
            raise ValueError(f"{claim_id} cannot attach time_seconds to a {kind} anchor")
        timestamp = anchor["time_seconds"]
        duration = source.get("duration_seconds")
        if not finite_number(timestamp) or timestamp < 0 or (duration is not None and timestamp >= duration):
            raise ValueError(f"{claim_id} has a time outside the {name} version")
    return source["type"]


def validate_packet(value):
    packet = require_object(value, "episode packet")
    episode = require_object(packet.get("episode"), "episode")
    identity = require_text(episode.get("identity"), "episode.identity")
    if identity not in {"verified", "unconfirmed"}:
        raise ValueError("episode.identity must be verified or unconfirmed")
    for field in ("show", "title"):
        require_text(episode.get(field), f"episode.{field}")
    for field in ("host", "guest"):
        if identity == "verified" or field in episode:
            require_text(episode.get(field), f"episode.{field}")
    if identity == "verified" or "publication_date" in episode:
        raw_date = require_text(episode.get("publication_date"), "episode.publication_date")
        if date.fromisoformat(raw_date).isoformat() != raw_date:
            raise ValueError("episode.publication_date must use YYYY-MM-DD")
    sources = validate_sources(packet.get("sources"))
    claims = packet.get("claims")
    if not isinstance(claims, list) or not claims:
        raise ValueError("claims must be a nonempty list")
    ids = set()
    for index, value in enumerate(claims, 1):
        claim = require_object(value, f"claim {index}")
        claim_id = require_text(claim.get("id"), f"claim {index}.id")
        if claim_id in ids:
            raise ValueError(f"duplicate claim ID {claim_id}")
        ids.add(claim_id)
        kind = require_text(claim.get("kind"), f"{claim_id}.kind")
        if kind not in SOURCE_REQUIREMENTS:
            raise ValueError(f"{claim_id}.kind is unknown")
        require_text(claim.get("text"), f"{claim_id}.text")
        require_text(claim.get("limitation"), f"{claim_id}.limitation")
        anchors = claim.get("anchors")
        if not isinstance(anchors, list) or not anchors:
            raise ValueError(f"{claim_id}.anchors must be a nonempty list")
        kinds = {validate_anchor(anchor, sources, claim_id) for anchor in anchors}
        if kinds.isdisjoint(SOURCE_REQUIREMENTS[kind]):
            raise ValueError(f"{claim_id} has no compatible source for {kind}")
        if kind == "reported" and not any(anchor["kind"] in {"timestamp", "text"} for anchor in anchors):
            raise ValueError(f"{claim_id} needs a spoken-content anchor in media or transcript")
        if kind == "chapter_heading" and not any(anchor["kind"] == "chapter" for anchor in anchors):
            raise ValueError(f"{claim_id} needs a chapter anchor")
    return len(claims), len(sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packet", type=Path, help="Path to a UTF-8 JSON episode packet")
    args = parser.parse_args()
    try:
        claims, sources = validate_packet(json.loads(args.packet.read_text(encoding="utf-8-sig")))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Invalid episode packet: {exc}\n")
    print(f"OK: {claims} claims, {sources} sources. Check factual accuracy against the cited material.")


if __name__ == "__main__":
    main()
