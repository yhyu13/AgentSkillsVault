"""Validate the structure of a domestication claim review table."""

import argparse
import collections
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

KINDS = {"origin", "behavior", "product", "mechanism", "legend", "other"}
VERDICTS = {"supported", "bounded", "unresolved", "folklore"}
ROLES = {"attribution", "direct", "context", "counter"}
TEXT_FIELDS = ("id", "claim", "taxon", "scope", "reason", "publication")
ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def known(value, choices):
    return isinstance(value, str) and value in choices


def public_link(value):
    if not nonblank(value) or any(char.isspace() for char in value):
        return False
    try:
        url = urlsplit(value)
        return (url.scheme in {"http", "https"} and bool(url.hostname)
                and url.username is None and url.password is None)
    except ValueError:
        return False


def validate(document):
    if not isinstance(document, dict) or not isinstance(document.get("claims"), list):
        return ["claims must be an array in a top-level object"]
    claims = document["claims"]
    if not claims:
        return ["claims cannot be empty"]

    issues = []
    seen = set()
    for number, row in enumerate(claims, 1):
        label = f"claims[{number - 1}]"
        if not isinstance(row, dict):
            issues.append(f"{label}: expected an object")
            continue
        for field in TEXT_FIELDS:
            if not nonblank(row.get(field)):
                issues.append(f"{label}.{field}: expected nonempty text")
        key = row.get("id")
        if isinstance(key, str):
            if not ID.fullmatch(key):
                issues.append(f"{label}.id: expected a short ASCII identifier")
            elif key in seen:
                issues.append(f"{label}.id: duplicate {key}")
            seen.add(key)

        verdict = row.get("verdict")
        if not known(row.get("kind"), KINDS):
            issues.append(f"{label}.kind: unknown kind")
        if not known(verdict, VERDICTS):
            issues.append(f"{label}.verdict: unknown verdict")
        elif verdict != "supported" and not nonblank(row.get("limit")):
            issues.append(f"{label}.limit: describe the scope limit or the missing evidence")

        entries = row.get("sources")
        if not isinstance(entries, list):
            issues.append(f"{label}.sources: expected an array")
            continue

        roles = set()
        for index, entry in enumerate(entries):
            location = f"{label}.sources[{index}]"
            if not isinstance(entry, dict):
                issues.append(f"{location}: expected an object")
                continue
            role = entry.get("role")
            if not known(role, ROLES):
                issues.append(f"{location}.role: unknown evidence role")
            if not public_link(entry.get("url")):
                issues.append(f"{location}.url: expected a public HTTP(S) URL without login details")
            for field in ("at", "what"):
                if not nonblank(entry.get(field)):
                    issues.append(f"{location}.{field}: expected nonempty text")
            if known(role, ROLES):
                roles.add(role)

        if verdict in ("supported", "bounded") and "direct" not in roles:
            issues.append(f"{label}: this verdict requires a direct source")
        if verdict == "folklore" and "attribution" not in roles:
            issues.append(f"{label}: folklore requires a source for the legend")
    return issues


def unique_object(pairs):
    keys = collections.Counter(key for key, _ in pairs)
    duplicates = [key for key, count in keys.items() if count > 1]
    if duplicates:
        raise ValueError("duplicate JSON fields: " + ", ".join(duplicates))
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", type=Path)
    path = parser.parse_args().table
    try:
        table = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_object)
    except (OSError, ValueError) as error:
        print(f"FAIL input: {error}")
        return 2
    errors = validate(table)
    if errors:
        print("FAIL\n" + "\n".join(errors))
        return 2
    counts = collections.Counter(row["verdict"] for row in table["claims"])
    print(f"PASS {len(table['claims'])} claims | " + ", ".join(
        f"{key}={counts[key]}" for key in sorted(counts)
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
