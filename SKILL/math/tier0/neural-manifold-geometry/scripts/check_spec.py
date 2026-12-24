#!/usr/bin/env python3
"""Validate a neural-manifold analysis spec before running geometry analysis.

Design gates enforced here:
- at least one negative-control contrast (expected = "ne");
- permutations per contrast >= 99 (single-tail p floor is 1/(B+1));
- every claim references existing contrast ids and declares claim_type;
- geometry_change claims must cover full, orth and parallel spaces;
- any causal vocabulary is rejected in claim text (put disclaimers in boundary).

Exit codes: 0 valid, 1 design violations, 2 usage or JSON error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

VERSION = "1.0.0"
CONTRAST_TYPES = {"dispersion_ratio", "separation"}
EXPECTED = {"lt", "gt", "ne"}
SPACES = {"full", "orth", "parallel"}
METRICS = {"distance", "angle"}
STRENGTHS = {"descriptive", "associative", "exploratory"}
CLAIM_TYPES = {"geometry_change", "single_contrast"}
ID_RE = re.compile(r"^[a-z][a-z0-9_\-]{2,47}$")
CAUSAL_ZH = ("证明", "导致", "造成", "引起", "因果", "归因", "引发", "致使")
CAUSAL_EN_RE = re.compile(r"\b(?:caus(?:e|es|ed|ing|al|ally|ality|ation|ative)|prov(?:e|es|ed|en|ing|able)|proofs?)\b", re.I)
SPEC_KEYS = {"name", "data", "description", "meta_columns", "permutations", "seed", "embedding", "contrasts", "claims", "boundary"}
CONTRAST_KEYS = {"id", "label", "type", "filter", "split_field", "a", "b", "space", "metric", "expected", "min_group_size", "permutations"}
CLAIM_KEYS = {"text", "contrast", "claim_type", "strength", "direction"}
EMBEDDING_KEYS = {"k", "center", "seed", "scope"}


def _causal_hits(text):
    hits = [word for word in CAUSAL_ZH if word in text]
    hits.extend(match.group(0) for match in CAUSAL_EN_RE.finditer(text))
    return sorted(set(hits))


def _sig_value(value):
    if isinstance(value, list):
        return tuple(sorted(repr(item) for item in value))
    return repr(value)

def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def validate_spec(spec):
    errors, warnings = [], []
    if not isinstance(spec, dict):
        return ["spec must be a JSON object"], warnings
    for key in sorted(set(spec.keys()) - SPEC_KEYS):
        errors.append(f"unknown top-level field: {key}")
    for key in ("name", "data", "meta_columns", "contrasts", "permutations", "seed", "claims", "boundary"):
        if key not in spec:
            errors.append(f"missing required field: {key}")
    if not isinstance(spec.get("name"), str) or not spec.get("name", "").strip():
        errors.append("name must be a non-empty string")
    if not isinstance(spec.get("data"), str) or not spec.get("data", "").strip():
        errors.append("data must be a path string")
    perms = spec.get("permutations", 0)
    if not _is_int(perms) or perms < 99 or perms > 20000:
        errors.append("permutations must be an integer in [99, 20000] (>=99 required for a usable permutation p floor)")
    seed = spec.get("seed", 0)
    if not _is_int(seed):
        errors.append("seed must be an integer")
    if "meta_columns" in spec:
        mc = spec["meta_columns"]
        if not isinstance(mc, list) or not mc or not all(isinstance(x, str) and x.strip() for x in mc):
            errors.append("meta_columns must be a non-empty list of strings")
        else:
            for needed in ("session", "condition"):
                if needed not in mc:
                    errors.append(f"meta_columns must include '{needed}'")
    if "embedding" in spec:
        emb = spec["embedding"]
        if not isinstance(emb, dict):
            errors.append("embedding must be an object")
        else:
            for key in sorted(set(emb.keys()) - EMBEDDING_KEYS):
                errors.append(f"unknown embedding field: {key}")
            k = emb.get("k", 3)
            if not _is_int(k) or not 1 <= k <= 20:
                errors.append("embedding.k must be an integer in [1, 20]")
            if emb.get("scope", "session") not in {"session", "pooled"}:
                errors.append("embedding.scope must be 'session' or 'pooled'")
            if "center" in emb and not isinstance(emb["center"], bool):
                errors.append("embedding.center must be a JSON boolean")
            if "seed" in emb and not _is_int(emb["seed"]):
                errors.append("embedding.seed must be an integer")
    claims = spec.get("claims", [])
    if not isinstance(claims, list):
        errors.append("claims must be a list")
        claims = []
    boundary = spec.get("boundary", [])
    if not isinstance(boundary, list) or not boundary or not all(isinstance(b, str) and b.strip() for b in boundary):
        errors.append("boundary must be a non-empty list of non-empty strings")
    contrasts = spec.get("contrasts")
    if not isinstance(contrasts, list) or not contrasts:
        errors.append("contrasts must be a non-empty list")
        contrasts = []
    ids, spaces_by_id = set(), {}
    has_negative_control = False
    for idx, c in enumerate(contrasts):
        tag = f"contrasts[{idx}]"
        if not isinstance(c, dict):
            errors.append(f"{tag}: must be an object")
            continue
        for key in sorted(set(c.keys()) - CONTRAST_KEYS):
            errors.append(f"{tag}: unknown field {key}")
        cid = c.get("id")
        if not isinstance(cid, str) or not ID_RE.match(cid):
            errors.append(f"{tag}: id must match ^[a-z][a-z0-9_-]{{2,47}}$")
        elif cid in ids:
            errors.append(f"{tag}: duplicate id {cid}")
        else:
            ids.add(cid)
            tag = f"contrast {cid}"
        ctype = c.get("type")
        if ctype not in CONTRAST_TYPES:
            errors.append(f"{tag}: type must be one of {sorted(CONTRAST_TYPES)}")
        if not isinstance(c.get("split_field"), str) or not c.get("split_field", "").strip():
            errors.append(f"{tag}: split_field is required")
        for side in ("a", "b"):
            if not isinstance(c.get(side), str) or not c.get(side, "").strip():
                errors.append(f"{tag}: {side} must be a non-empty string")
        if isinstance(c.get("a"), str) and c.get("a") == c.get("b"):
            errors.append(f"{tag}: a and b must differ")
        if c.get("expected") not in EXPECTED:
            errors.append(f"{tag}: expected must be one of {sorted(EXPECTED)}")
        elif c.get("expected") == "ne":
            has_negative_control = True
        if ctype == "separation" and c.get("expected") == "lt":
            errors.append(f"{tag}: separation statistic is non-negative; expected must be gt or ne")
        space = c.get("space", "full")
        if space not in SPACES:
            errors.append(f"{tag}: space must be one of {sorted(SPACES)}")
        if isinstance(cid, str):
            spaces_by_id[cid] = space
        flt = c.get("filter", {})
        if not isinstance(flt, dict):
            errors.append(f"{tag}: filter must be an object")
        else:
            for k, v in flt.items():
                if not isinstance(k, str) or not k.strip():
                    errors.append(f"{tag}: filter keys must be non-empty strings")
                if isinstance(v, list):
                    if not v or not all(isinstance(x, str) and x.strip() for x in v):
                        errors.append(f"{tag}: filter[{k}] list must contain non-empty strings")
                elif not isinstance(v, str) or not v.strip():
                    errors.append(f"{tag}: filter[{k}] must be a non-empty string or list of strings")
        if ctype == "dispersion_ratio" and c.get("metric", "distance") not in METRICS:
            errors.append(f"{tag}: metric must be one of {sorted(METRICS)}")
        if ctype in CONTRAST_TYPES:
            mg = c.get("min_group_size", 2 if ctype == "dispersion_ratio" else 1)
            if not _is_int(mg) or mg < 1 or mg > 100000:
                errors.append(f"{tag}: min_group_size must be an integer in [1, 100000]")
            elif ctype == "dispersion_ratio" and mg < 2:
                errors.append(f"{tag}: dispersion_ratio needs min_group_size >= 2")
        if "permutations" in c:
            cp = c.get("permutations")
            if not _is_int(cp) or cp < 99 or cp > 20000:
                errors.append(f"{tag}: per-contrast permutations must be an integer in [99, 20000]")
    if contrasts and not has_negative_control:
        errors.append("spec must include at least one negative-control contrast with expected 'ne'")
    for idx, cl in enumerate(claims):
        tag = f"claims[{idx}]"
        if not isinstance(cl, dict):
            errors.append(f"{tag}: must be an object")
            continue
        for key in sorted(set(cl.keys()) - CLAIM_KEYS):
            errors.append(f"{tag}: unknown field {key}")
        text = cl.get("text", "")
        if not isinstance(text, str) or len(text.strip()) < 4:
            errors.append(f"{tag}: text must be a non-empty sentence")
        else:
            hits = _causal_hits(text)
            if hits:
                errors.append(f"{tag}: causal wording {hits} is not allowed in claim text; reword observationally and put disclaimers in boundary")
        ref = cl.get("contrast")
        refs = [ref] if isinstance(ref, str) else ref
        valid_refs = []
        if not isinstance(refs, list) or not refs or not all(isinstance(x, str) for x in refs):
            errors.append(f"{tag}: contrast must be an id or a non-empty list of ids")
        else:
            for rid in refs:
                if rid not in ids:
                    errors.append(f"{tag}: contrast {rid} does not reference a declared contrast id")
                else:
                    valid_refs.append(rid)
        claim_type = cl.get("claim_type")
        if claim_type not in CLAIM_TYPES:
            errors.append(f"{tag}: claim_type must be one of {sorted(CLAIM_TYPES)}")
        if cl.get("strength") not in STRENGTHS:
            errors.append(f"{tag}: strength must be one of {sorted(STRENGTHS)}")
        direction = cl.get("direction")
        if direction not in {"lt", "gt", "ne", None}:
            errors.append(f"{tag}: direction must be lt, gt, ne or null")
        if claim_type == "geometry_change" and valid_refs:
            covered = {spaces_by_id.get(rid, "full") for rid in valid_refs}
            missing = {"full", "orth", "parallel"} - covered
            if missing:
                errors.append(f"{tag}: geometry_change claim must cover spaces {sorted(missing)}")
            by_id = {x.get("id"): x for x in contrasts if isinstance(x, dict)}
            ref_objs = [by_id[rid] for rid in valid_refs if rid in by_id]
            sigs = set()
            for obj in ref_objs:
                flt_obj = obj.get("filter")
                if not isinstance(flt_obj, dict):
                    flt_obj = {}
                sigs.add((obj.get("type"),
                          tuple(sorted((k, _sig_value(v)) for k, v in flt_obj.items())),
                          obj.get("split_field"), obj.get("a"), obj.get("b"),
                          obj.get("metric", "distance") if obj.get("type") == "dispersion_ratio" else "separation"))
            if len(sigs) > 1:
                errors.append(f"{tag}: geometry_change contrasts must share type/filter/split_field/a/b/metric (only space may differ)")
        if direction and valid_refs:
            targets = [x for x in contrasts if isinstance(x, dict) and x.get("id") in valid_refs]
            if targets and not any(t.get("expected") == direction for t in targets):
                warnings.append(f"{tag}: claim direction {direction} is not the expected direction of any referenced contrast")
    return errors, warnings


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(description="Validate a neural-manifold analysis spec")
    ap.add_argument("spec")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        raw = Path(args.spec).read_text(encoding="utf-8-sig")
        spec = json.loads(raw)
    except Exception as exc:
        print(f"ERROR: cannot read spec: {exc}", file=sys.stderr)
        return 2
    errors, warnings = validate_spec(spec)
    if args.json:
        print(json.dumps({"valid": not errors, "errors": errors, "warnings": warnings}, ensure_ascii=False, indent=2))
    else:
        print(f"spec: {args.spec}")
        print(f"result: {'PASS' if not errors else 'FAIL'} errors={len(errors)} warnings={len(warnings)}")
        for e in errors:
            print(f"ERROR: {e}")
        for w in warnings:
            print(f"WARN: {w}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
