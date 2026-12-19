#!/usr/bin/env python3
"""Structural audit for a deep-learning experiment plan.

This is a plan linter, not a fairness engine. It catches schema omissions and
explicit contradictions, but cannot prove labels are honest, that two code
configurations really differ by one factor, or that an observed effect is real.
"""
import json
import re
import sys
from pathlib import Path

TYPE_ALIASES = {
    "基础实验": "基础实验", "基础": "基础实验", "basic": "基础实验", "baseline": "基础实验",
    "改进实验": "改进实验", "改进": "改进实验", "improvement": "改进实验",
    "消融实验": "消融实验", "消融": "消融实验", "ablation": "消融实验",
    "对比实验": "对比实验", "对比": "对比实验", "comparison": "对比实验",
    "泛化实验": "泛化实验", "泛化": "泛化实验", "generalization": "泛化实验",
    "域适应": "泛化实验", "域适应实验": "泛化实验", "domain_adaptation": "泛化实验",
}
EXPECTED_TYPES = {"基础实验", "改进实验", "消融实验", "对比实验", "泛化实验"}
STATUSES = {"PLANNED", "RUNNING", "COMPLETED", "EXCLUDED"}
PROTOCOL_REQUIRED = (
    "scope", "train_split", "validation_split", "test_split", "primary_metric",
    "seeds", "group_key", "search_budget", "decision_rule", "contamination_check",
    "evaluation_variance_control", "split_registry", "claims",
)
ROW_REQUIRED = {
    "experiment_id", "claim", "type", "baseline", "change", "frozen_factors",
    "train_data", "test_data", "metric", "seeds", "budget", "decision_rule",
    "source_protocol", "comparability", "cost_metric", "result", "status",
}
SOURCE_PROTOCOLS = {"reproduced", "official", "external"}
COMPARABILITY = {"same_protocol", "different_protocol", "unknown", "not_applicable"}
ABLATION_DIRECTIONS = {"cumulative", "leave_one_out"}
TARGET_USAGE = {"none", "unlabeled", "labels", "validation", "early_stop"}
TRANSFER_MODES = {"frozen_evaluation", "target_adaptation", "retrained_target", "cross_backbone"}
SPLIT_ROLES = {"train", "validation", "test", "unlabeled", "external"}
SPLIT_DOMAINS = {"source", "target", "secondary_backbone", "external", "mixed"}
TARGET_BEARING_DOMAINS = {"target", "mixed"}
EVAL_VARIANCE = {"fixed_decoding", "seed_averaged", "not_applicable"}
EFFICIENCY_RE = re.compile(
    r"轻量|高效|实时|低延迟|低时延|低开销|低显存|省显存|低功耗|低内存|模型.{0,8}(?:更小|更少)|"
    r"时延.{0,8}(?:不越界|更短)|"
    r"(?:参数|模型(?:大小|容量)?|容量|开销|成本|占用|显存|内存|延迟|时延|速度|吞吐|部署|推理)"
    r".{0,20}(?:更小|更少|更低|更省|更快|减少|降低|压缩)|"
    r"(?:更小|更少|更低|更省|更快).{0,20}"
    r"(?:参数|模型|开销|成本|占用|显存|内存|延迟|时延|速度|吞吐|推理)|"
    r"(?:减少|降低|压缩).{0,12}(?:参数|开销|成本|占用|显存|内存|延迟|时延|速度|吞吐|推理)|"
    r"低(?:开销|延迟|时延|显存|成本)|"
    r"lightweight|real.?time|low.?latency|low.?overhead|low.?memory|"
    r"smaller|cheaper|faster|params?|flops?|throughput",
    re.I,
)
JOINT_RE = re.compile(r"组合|交互|协同|联合|joint|combined|interaction", re.I)


def _is_list_of_strings(value):
    return isinstance(value, list) and bool(value) and all(isinstance(x, str) and x.strip() for x in value)


def _is_list_of_ints(value):
    return isinstance(value, list) and bool(value) and all(isinstance(x, int) and not isinstance(x, bool) for x in value)


def _row_type(value):
    return TYPE_ALIASES.get(str(value).strip().lower())


def _seeds_ok(value, source_protocol):
    if source_protocol in {"official", "external"} and value == "not_reported":
        return True
    return _is_list_of_ints(value)


def _is_permutation_rule(rule):
    text = str(rule).lower()
    return any(term in text for term in ("permutation", "randomization", "sign_flip", "sign-flip"))


def _min_two_sided_permutation_p(n):
    return 2.0 / (2 ** n)


def audit(plan):
    errors, warnings = [], []
    if not isinstance(plan, dict):
        return ["plan must be a JSON object"], warnings
    protocol = plan.get("protocol")
    if not isinstance(protocol, dict):
        return ["protocol must be an object"], warnings

    for key in PROTOCOL_REQUIRED:
        if protocol.get(key) in (None, "", [], {}):
            errors.append(f"protocol missing: {key}")
    if protocol.get("scope") not in {"full_paper", "single_claim"}:
        errors.append("protocol.scope must be full_paper or single_claim")
    if protocol.get("contamination_check") not in {"checked", "not_applicable"}:
        errors.append("protocol.contamination_check must be checked or not_applicable")
    if protocol.get("evaluation_variance_control") not in EVAL_VARIANCE:
        errors.append(f"protocol.evaluation_variance_control must be one of {sorted(EVAL_VARIANCE)}")
    protocol_seeds = protocol.get("seeds")
    if not _is_list_of_ints(protocol_seeds):
        errors.append("protocol.seeds must be a non-empty integer list")
        protocol_seeds = []
    elif len(protocol_seeds) < 9:
        warnings.append("protocol.seeds fewer than nine; inferential claims need a power check")
    alpha = protocol.get("alpha", 0.05)
    if not isinstance(alpha, (int, float)) or isinstance(alpha, bool) or not 0 < alpha < 1:
        errors.append("protocol.alpha must be a number between 0 and 1")

    splits = protocol.get("split_registry")
    if not isinstance(splits, dict):
        errors.append("protocol.split_registry must map split names to roles")
        splits = {}
    else:
        for name, spec in splits.items():
            if not isinstance(spec, dict):
                errors.append(f"split_registry.{name}: spec must be an object")
                continue
            spec["role"] = str(spec.get("role", "")).strip().lower()
            spec["domain"] = str(spec.get("domain", "")).strip().lower()
            if spec["role"] not in SPLIT_ROLES:
                errors.append(f"split_registry.{name}: role must be one of {sorted(SPLIT_ROLES)}")
            if spec["domain"] not in SPLIT_DOMAINS:
                errors.append(f"split_registry.{name}: domain must be one of {sorted(SPLIT_DOMAINS)}")
        role_by_name = {name: spec.get("role") for name, spec in splits.items() if isinstance(spec, dict)}
        for key, wanted in (("train_split", "train"), ("validation_split", "validation"), ("test_split", "test")):
            name = protocol.get(key)
            if name not in role_by_name:
                errors.append(f"protocol.{key} is not declared in split_registry")
            elif role_by_name[name] != wanted:
                errors.append(f"protocol.{key} must point to a {wanted} split")

    claims = protocol.get("claims")
    if not isinstance(claims, dict) or not claims:
        errors.append("protocol.claims must map claim ids to falsifiable text")
        claims = {}
    for claim_id, text in claims.items():
        if not isinstance(text, str) or len(text.strip()) < 12:
            errors.append(f"claim {claim_id}: text is too short to be falsifiable")
    if "efficiency_claims" not in protocol:
        errors.append("protocol.efficiency_claims must be present; use [] only when no claim is about cost")
    efficiency_claims = protocol.get("efficiency_claims", [])
    if not isinstance(efficiency_claims, list) or any(c not in claims for c in efficiency_claims):
        errors.append("protocol.efficiency_claims must be a list of defined claim ids")
        efficiency_claims = []
    if isinstance(protocol.get("decision_rule"), str) and ("bca" in protocol["decision_rule"].lower() or "bootstrap" in protocol["decision_rule"].lower()) and protocol_seeds and len(protocol_seeds) < 20:
        warnings.append("BCa/bootstrap with fewer than 20 paired runs has weak coverage; use permutation or mark exploratory")
    if _is_permutation_rule(protocol.get("decision_rule", "")) and protocol_seeds:
        min_p = _min_two_sided_permutation_p(len(protocol_seeds))
        threshold = float(protocol.get("alpha", 0.05)) / max(1, len(claims))
        if min_p > threshold:
            errors.append(
                f"decision_rule permutation with {len(protocol_seeds)} seeds has minimum p={min_p:.4f} "
                f"> Holm threshold {threshold:.4f}; add seeds or use a small-sample interval method"
            )

    experiments = plan.get("experiments")
    if not isinstance(experiments, list) or not experiments:
        return errors + ["experiments must be a non-empty list"], warnings

    ids, seen_types, normalized_rows = set(), set(), []
    for index, row in enumerate(experiments):
        if not isinstance(row, dict):
            errors.append(f"row_{index}: experiment must be an object")
            continue
        label = str(row.get("experiment_id") or f"row_{index}")
        missing = ROW_REQUIRED - row.keys()
        if missing:
            errors.append(f"{label}: missing {sorted(missing)}")
        if label in ids:
            errors.append(f"{label}: duplicate experiment_id")
        ids.add(label)

        normalized = _row_type(row.get("type"))
        if not normalized:
            errors.append(f"{label}: unknown type {row.get('type')!r}")
        else:
            seen_types.add(normalized)

        claim = row.get("claim")
        if claim not in claims:
            errors.append(f"{label}: claim {claim!r} is not defined in protocol.claims")
        claim_text = str(claims.get(claim, ""))

        change = row.get("change")
        if not _is_list_of_strings(change):
            errors.append(f"{label}: change must be a non-empty string list")
            change = []
        frozen = row.get("frozen_factors")
        if not _is_list_of_strings(frozen):
            errors.append(f"{label}: frozen_factors must be a non-empty string list")
            frozen = []
        for field in ("baseline", "metric", "budget", "decision_rule", "cost_metric"):
            if not isinstance(row.get(field), str) or not row[field].strip():
                errors.append(f"{label}: {field} must be non-empty")
        if "joint_change" in row and not isinstance(row["joint_change"], bool):
            errors.append(f"{label}: joint_change must be boolean")
        if row.get("source_protocol") not in SOURCE_PROTOCOLS:
            errors.append(f"{label}: source_protocol must be one of {sorted(SOURCE_PROTOCOLS)}")
        if row.get("comparability") not in COMPARABILITY:
            errors.append(f"{label}: comparability must be one of {sorted(COMPARABILITY)}")
        if row.get("source_protocol") == "reproduced" and row.get("comparability") != "same_protocol":
            errors.append(f"{label}: reproduced result requires comparability=same_protocol")
        if row.get("source_protocol") == "external" and row.get("comparability") == "not_applicable":
            errors.append(f"{label}: external result needs a comparability assessment")

        seeds = row.get("seeds")
        if not _seeds_ok(seeds, row.get("source_protocol")):
            errors.append(f"{label}: seeds must be an integer list, or not_reported for official/external")
            seeds = []
        elif isinstance(seeds, list):
            if len(seeds) != len(set(seeds)):
                errors.append(f"{label}: duplicate seeds")
            elif len(seeds) < 2:
                errors.append(f"{label}: fewer than two seeds")
            elif row.get("source_protocol") == "reproduced" and len(seeds) < 9:
                warnings.append(f"{label}: fewer than nine seeds; treat inference as exploratory")
            if row.get("source_protocol") == "reproduced" and len(seeds) < 20 and ("bca" in str(row.get("decision_rule", "")).lower() or "bootstrap" in str(row.get("decision_rule", "")).lower()):
                warnings.append(f"{label}: BCa/bootstrap with fewer than 20 paired runs has weak coverage")
            if row.get("source_protocol") == "reproduced" and protocol_seeds and set(seeds) != set(protocol_seeds):
                errors.append(f"{label}: seeds do not match protocol.seeds; paired design is broken")
        if isinstance(seeds, list) and row.get("source_protocol") == "reproduced" and _is_permutation_rule(row.get("decision_rule", "")):
            min_p = _min_two_sided_permutation_p(len(seeds))
            threshold = float(protocol.get("alpha", 0.05)) / max(1, len(claims))
            if min_p > threshold:
                errors.append(f"{label}: row permutation minimum p={min_p:.4f} misses Holm threshold {threshold:.4f}")

        status = row.get("status")
        if status not in STATUSES:
            errors.append(f"{label}: status must be uppercase {sorted(STATUSES)}")
        result = row.get("result")
        if status == "PLANNED" and result != "NOT_RUN":
            errors.append(f"{label}: PLANNED must use result=NOT_RUN")
        if status in {"COMPLETED", "EXCLUDED"} and result in (None, "NOT_RUN"):
            errors.append(f"{label}: {status} requires a recorded result")
        if status == "EXCLUDED" and not row.get("exclusion_reason"):
            errors.append(f"{label}: EXCLUDED requires exclusion_reason")
        if status in {"COMPLETED", "EXCLUDED"}:
            evidence = str(row.get("evidence_ref") or "").strip()
            if len(evidence) < 8 or evidence.lower() in {"todo", "tbd", "placeholder", "none"}:
                errors.append(f"{label}: {status} requires a concrete evidence_ref")

        train, test = row.get("train_data"), row.get("test_data")
        if not isinstance(train, str) or not train.strip() or not isinstance(test, str) or not test.strip():
            errors.append(f"{label}: train_data and test_data must be non-empty")
        else:
            if train == test:
                errors.append(f"{label}: train_data and test_data must differ")
            for field_name, split_name in (("train_data", train), ("test_data", test)):
                if split_name not in splits:
                    errors.append(f"{label}: {field_name} {split_name!r} is not declared in split_registry")
            train_role = splits.get(train, {}).get("role") if isinstance(splits.get(train), dict) else None
            test_role = splits.get(test, {}).get("role") if isinstance(splits.get(test), dict) else None
            if train_role not in {"train", "unlabeled", "external"}:
                errors.append(f"{label}: train_data must have role train, unlabeled or external")
            if test_role != "test":
                errors.append(f"{label}: test_data must have role test")
            if test == protocol.get("validation_split"):
                errors.append(f"{label}: test_data must not be the validation split")

        if normalized in {"改进实验", "消融实验"} and row.get("source_protocol") != "reproduced":
            errors.append(f"{label}: improvement/ablation rows must be locally reproduced")
        if normalized in {"改进实验", "消融实验"} and len(change) > 1:
            if not JOINT_RE.search(claim_text) and row.get("joint_change") is not True:
                errors.append(f"{label}: multi-factor change must be an explicit joint claim")

        if normalized == "消融实验":
            direction = row.get("ablation_direction")
            if direction not in ABLATION_DIRECTIONS:
                errors.append(f"{label}: ablation_direction must be cumulative or leave_one_out")
            frozen_set = {str(x).strip().lower() for x in frozen}
            if "data" not in frozen_set or "budget" not in frozen_set:
                errors.append(f"{label}: ablation must freeze exact factors data and budget")
            joined = " ".join(change).lower()
            if direction == "leave_one_out" and not re.search(r"remove|drop|disable|移除|删除|关闭", joined):
                errors.append(f"{label}: leave_one_out change must name what is removed")
            if direction == "cumulative" and not re.search(r"add|enable|加入|增加|启用", joined):
                errors.append(f"{label}: cumulative change must name what is added")
            if direction == "leave_one_out" and row.get("baseline") == "external_baseline":
                errors.append(f"{label}: leave_one_out needs a full-model baseline, not external_baseline")

        if normalized == "泛化实验":
            usage = row.get("target_data_usage")
            mode = row.get("transfer_mode")
            if usage not in TARGET_USAGE:
                errors.append(f"{label}: target_data_usage must be one of {sorted(TARGET_USAGE)}")
            if mode not in TRANSFER_MODES:
                errors.append(f"{label}: transfer_mode must be one of {sorted(TRANSFER_MODES)}")
            is_adaptation = str(row.get("type")).strip().lower() in {"域适应", "域适应实验", "domain_adaptation"}
            if is_adaptation and usage == "none":
                errors.append(f"{label}: domain adaptation must record target-domain information usage")
            if not is_adaptation and usage != "none":
                errors.append(f"{label}: a pure generalization row must use target_data_usage=none")
            train_domain = splits.get(train, {}).get("domain") if isinstance(splits.get(train), dict) else None
            if train_domain in TARGET_BEARING_DOMAINS and usage == "none":
                errors.append(f"{label}: pure generalization cannot train on target-bearing data")
            if mode == "frozen_evaluation":
                frozen_set = {str(x).strip().lower() for x in frozen}
                if not frozen_set & {"weights", "checkpoint", "frozen_model"}:
                    errors.append(f"{label}: frozen_evaluation must freeze weights/checkpoint")
                if usage != "none":
                    errors.append(f"{label}: frozen_evaluation must not use target information")
                if train_domain in TARGET_BEARING_DOMAINS:
                    errors.append(f"{label}: frozen_evaluation cannot train on target-bearing data")
                test_domain = splits.get(test, {}).get("domain") if isinstance(splits.get(test), dict) else None
                if train_domain == test_domain:
                    errors.append(f"{label}: frozen generalization does not change the environment")
            if mode in {"target_adaptation", "retrained_target"} and usage == "none":
                errors.append(f"{label}: {mode} must record target information usage")

        normalized_rows.append((label, normalized, row, claim, claim_text, change, frozen, seeds, train, test))

    by_id = {row.get("experiment_id"): row for row in experiments if isinstance(row, dict)}

    def referenced_chain_has_cycle(start):
        seen, cursor = set(), start
        while cursor in by_id:
            if cursor in seen:
                return True
            seen.add(cursor)
            nxt = by_id[cursor].get("baseline")
            if nxt == "external_baseline" or nxt not in by_id:
                return False
            cursor = nxt
        return False

    for label, normalized, row, claim, claim_text, change, frozen, seeds, train, test in normalized_rows:
        baseline = row.get("baseline")
        if baseline == "external_baseline":
            if normalized not in {"基础实验", "泛化实验"}:
                errors.append(f"{label}: external_baseline is only valid for base/generalization")
        elif baseline not in by_id:
            errors.append(f"{label}: baseline {baseline!r} does not reference an experiment")
        else:
            if baseline == label:
                errors.append(f"{label}: baseline cannot reference itself")
            if referenced_chain_has_cycle(label):
                errors.append(f"{label}: baseline reference chain contains a cycle")
            base_row = by_id[baseline]
            ancestor = base_row
            seen_ancestors = set()
            while ancestor is not None:
                if ancestor.get("status") == "EXCLUDED":
                    errors.append(f"{label}: baseline chain contains an EXCLUDED experiment")
                    break
                parent = ancestor.get("baseline")
                if parent in seen_ancestors or parent not in by_id:
                    break
                seen_ancestors.add(parent)
                ancestor = by_id[parent]
            if base_row.get("test_data") != test:
                if row.get("source_protocol") == "reproduced" and base_row.get("source_protocol") == "reproduced":
                    errors.append(f"{label}: baseline uses a different test_data")
                else:
                    warnings.append(f"{label}: external baseline uses a different test_data; reference comparison only")
            if base_row.get("metric") != row.get("metric"):
                errors.append(f"{label}: baseline uses a different metric")
            if row.get("source_protocol") == "reproduced" and base_row.get("source_protocol") == "reproduced":
                if _is_list_of_ints(base_row.get("seeds")) and _is_list_of_ints(seeds):
                    if set(base_row["seeds"]) != set(seeds):
                        errors.append(f"{label}: baseline uses a different seed set")
                if base_row.get("budget") != row.get("budget"):
                    errors.append(f"{label}: baseline uses a different training budget")
                if normalized in {"改进实验", "消融实验"}:
                    if set(base_row.get("frozen_factors") or []) != set(frozen):
                        errors.append(f"{label}: baseline uses different frozen_factors")
                if normalized == "泛化实验" and row.get("transfer_mode") == "frozen_evaluation" and base_row.get("transfer_mode") == "frozen_evaluation":
                    if base_row.get("train_data") != train:
                        errors.append(f"{label}: frozen generalization baseline uses different train_data")
                if normalized in {"改进实验", "消融实验"} and base_row.get("train_data") != train:
                    errors.append(f"{label}: baseline uses different train_data")
            else:
                warnings.append(f"{label}: external/official baseline is reference-only; seeds and budget are not paired")

        if (claim in efficiency_claims or EFFICIENCY_RE.search(claim_text + " " + " ".join(change))):
            if str(row.get("cost_metric", "none")).strip().lower() in {"", "none", "n/a"}:
                errors.append(f"{label}: efficiency claim needs a concrete cost_metric")

        if normalized == "消融实验" and baseline in by_id:
            base_direction = by_id[baseline].get("ablation_direction")
            if row.get("ablation_direction") == "leave_one_out" and _row_type(by_id[baseline].get("type")) == "基础实验":
                errors.append(f"{label}: leave_one_out baseline must be a full/ablation model, not the base experiment")
            if row.get("ablation_direction") == "leave_one_out" and base_direction == "cumulative":
                errors.append(f"{label}: leave_one_out cannot use a cumulative row as baseline")
            if row.get("ablation_direction") == "cumulative" and base_direction == "leave_one_out":
                errors.append(f"{label}: cumulative cannot use a leave_one_out row as baseline")

    # Explicit cross-row data reuse and orphan claims.
    train_keys = {(r[8], r[2].get("experiment_id")) for r in normalized_rows if r[8]}
    for label, normalized, row, claim, claim_text, change, frozen, seeds, train, test in normalized_rows:
        if test and any(test == key for key, other in train_keys if other != label):
            errors.append(f"{label}: test_data is used as train_data by another experiment")
    used_claims = {r[3] for r in normalized_rows}
    for claim in claims:
        if claim not in used_claims:
            warnings.append(f"claim {claim} has no experiment row")

    for claim in claims:
        rows = [r for r in normalized_rows if r[3] == claim]
        if not rows:
            continue
        directions = {r[2].get("ablation_direction") for r in rows if r[1] == "消融实验"}
        if len(directions) > 1:
            errors.append(f"claim {claim}: cumulative and leave-one-out ablations are mixed")
        gen_rows = [r for r in rows if r[1] == "泛化实验"]
        if gen_rows:
            groups = {}
            for item in gen_rows:
                groups.setdefault(item[9], []).append(item)
            for target_test, group in groups.items():
                if len(group) < 2:
                    errors.append(f"claim {claim}: target {target_test} lacks a baseline/changed pair")
                    continue
                ids = {r[2].get("experiment_id") for r in group}
                anchors = [r for r in group if r[2].get("baseline") == "external_baseline" or r[2].get("baseline") in ids]
                if not anchors:
                    errors.append(f"claim {claim}: target {target_test} lacks a source or internal comparison anchor")
                changed = [r for r in group if r[2].get("transfer_mode") != "frozen_evaluation"]
                if not changed and len(group) < 2:
                    errors.append(f"claim {claim}: target {target_test} has no changed-model row")

    if protocol.get("scope") == "full_paper":
        missing_types = EXPECTED_TYPES - seen_types
        if missing_types:
            warnings.append(f"full_paper plan does not cover: {sorted(missing_types)}")
    elif protocol.get("scope") == "single_claim" and len(claims) != 1:
        warnings.append("single_claim scope usually has exactly one claim")

    return errors, warnings


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print("usage: python scripts/audit_plan.py plan.json")
        return 2
    try:
        plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError) as exc:
        print(f"INPUT ERROR: {exc}")
        return 2
    try:
        errors, warnings = audit(plan)
    except Exception as exc:
        print(f"INTERNAL VALIDATION ERROR: {type(exc).__name__}: {exc}")
        return 2
    for item in warnings:
        print(f"WARN: {item}")
    for item in errors:
        print(f"ERROR: {item}")
    print(f"STRUCTURE AUDIT: {len(errors)} error(s), {len(warnings)} warning(s)")
    print("SCOPE: schema and explicit contradictions only; not empirical or causal validation")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
