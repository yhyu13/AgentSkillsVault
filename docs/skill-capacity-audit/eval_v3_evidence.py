"""Verify a private, examiner-frozen trial. Never execute a candidate or grader.

The caller runs a reviewed verifier on a separate host. Only the host operator
can enrol identities and pin the current (not cherry-picked) receipt chain.
"""
from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import shutil
import subprocess
import tempfile
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from eval_evidence import _unique

TRUST = Path.home() / ".config" / "agentskillsvault" / "eval-v3.json"
ROLES = ("designer", "examiner", "evaluator", "human")
KINDS = ("success", "failure", "counterfactual", "insufficient", "adjacent")
STAGES = ("check", "development", "heldout")
LAYERS = ("glossary", "model", "dependencies", "decisions", "communication", "transfer", "errors")
DOCS = {"plan": "examiner", "results": "evaluator", "review": "human"}
ARMS = {"check": "C", "development": "ABC", "heldout": "ABC"}
# Predeclared per comparison. Two contrasts per stage, closed sequential testing.
MIN_FAMILIES, MIN_GAIN, ALPHA = 8, 0.10, 0.025


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def valid_sha(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-f0-9]{64}", value))


def label(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", value))


def note(value):
    return isinstance(value, str) and bool(value.strip())


def exact(data, fields):
    require(isinstance(data, dict) and set(data) == set(fields.split()), "unexpected or missing evidence fields")


def decode(raw):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                          parse_constant=lambda _: require(False, "nonfinite number"))
    except (ValueError, RecursionError):
        # Never echo a private question, object name, or duplicate field.
        raise ValueError("invalid evidence JSON") from None


def comparable(raw):
    """Keep raw evidence intact. Use a second key for obvious prompt recycling."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return digest(raw)
    text = unicodedata.normalize("NFKC", text).casefold()
    return digest("".join(c for c in text if not c.isspace() and
                          unicodedata.category(c) != "Cf").encode("utf-8"))


def check_environment(env):
    exact(env, "model revision settings tools budget")
    require(all(note(env[k]) for k in ("model", "revision", "settings", "tools")), "incomplete environment")
    exact(env["budget"], "tokens latency_ms")
    require(all(type(value) is int and 0 < value < 2**53 for value in env["budget"].values()),
            "a positive integer token and elapsed-time budget is required per run")
    return env["budget"]


def regular(path):
    require(path.resolve(strict=True) == path and path.is_file(), "redirected or missing evidence")
    return path.read_bytes()


class Receipts:
    def __init__(self, directory, skill):
        self.root = Path(directory).resolve(strict=True)
        require(self.root.is_dir() and TRUST.is_file(), "evaluator trust policy unavailable")
        pin = TRUST.resolve(strict=True)
        require(not pin.is_relative_to(self.root) and not pin.is_relative_to(Path(__file__).resolve().parents[2]),
                "trust policy must be outside the evidence bundle and vault")
        trust = decode(regular(TRUST))
        exact(trust, "keys bindings")
        keys = trust["keys"]
        exact(keys, " ".join(ROLES))
        self.keys = keys
        identities, public = set(), set()
        for owner in keys.values():
            exact(owner, "id public")
            key = owner["public"]
            require(label(owner["id"]) and isinstance(key, str)
                    and re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/]{68}", key), "invalid signer")
            raw = base64.b64decode(key.split()[1], validate=True)
            require(raw.startswith(b"\0\0\0\x0bssh-ed25519\0\0\0 ") and len(raw) == 51,
                    "invalid public key")
            identities.add(owner["id"].casefold())
            public.add(raw)
        require(len(identities) == len(public) == len(ROLES), "roles must be independent")
        require(isinstance(trust["bindings"], dict), "missing approved bindings")
        self.pins = trust["bindings"].get(skill)
        exact(self.pins, "plan results review")
        require(valid_sha(self.pins["plan"]) and (self.pins["results"] is None or valid_sha(self.pins["results"]))
                and (self.pins["review"] is None or valid_sha(self.pins["review"])), "missing host pins")
        self.verified = set()

    def signed(self, name):
        require(valid_sha(self.pins[name]), f"missing {name} pin")
        role = DOCS[name]
        owner = self.keys[role]
        path = self.root / (name + ".json")
        raw = regular(path)
        require(digest(raw) == self.pins[name], f"unexpected {name} fingerprint")
        signature = regular(path.with_suffix(".json.sig"))
        program = shutil.which("ssh-keygen")
        require(program, "OpenSSH signature verifier unavailable")
        with tempfile.TemporaryDirectory() as tmp:
            signers, sig = Path(tmp) / "signers", Path(tmp) / "signature"
            signers.write_bytes(f"{owner['id']} {owner['public']}\n".encode("ascii"))
            sig.write_bytes(signature)
            command = [program, "-Y", "verify", "-n", "vault-eval-v3-" + name,
                       "-f", str(signers), "-I", owner["id"], "-s", str(sig)]
            try:
                result = subprocess.run(command, input=raw, capture_output=True, cwd=tmp, timeout=10)
            except subprocess.TimeoutExpired:
                raise ValueError("signature verification timed out") from None
            require(result.returncode == 0, f"invalid {role} signature")
        return decode(raw)

    def proof(self, sha):
        require(valid_sha(sha), "invalid proof fingerprint")
        raw = regular(self.root / "objects" / sha)
        require(digest(raw) == sha and raw.strip(), "invalid proof object")
        self.verified.add(sha)
        return raw


def read_plan(bundle, row, public_tasks=()):
    plan = bundle.signed("plan")
    exact(plan, "schema skill package runtime subject target design designer previous environment protocol repeats cases schedule")
    require(plan["schema"] == "vault-eval/3" and plan["skill"] == row["skill"]
            and plan["package"] == row["package_sha256"] and valid_sha(plan["package"])
            and plan["runtime"] == row["runtime_sha256"] and valid_sha(plan["runtime"])
            and plan["subject"] == row["subject"] and plan["target"] == row["target_sha256"]
            and valid_sha(plan["target"])
            and plan["design"] == row["design_sha256"] and valid_sha(plan["design"]),
            "wrong skill, package version or design")
    require(plan["designer"] == bundle.keys["designer"]["id"], "wrong designer")
    require(type(plan["repeats"]) is int and 1 <= plan["repeats"] <= 100, "invalid repeat count")
    env = decode(bundle.proof(plan["environment"]))
    check_environment(env)
    bundle.proof(plan["protocol"])
    require(isinstance(plan["cases"], list) and plan["cases"], "empty case plan")
    cases, tasks, sources, families = {}, set(), {}, {}
    reserved = {comparable(text.encode("utf-8")) for text in public_tasks}
    oracles = set()
    kinds = defaultdict(set)
    for case in plan["cases"]:
        exact(case, "id stage kind family domain task oracle source variant_of")
        require(all(label(case[k]) for k in ("id", "family", "domain"))
                and case["id"] not in cases, "invalid or duplicate case")
        stage, kind = case["stage"], case["kind"]
        require(stage in STAGES and kind in KINDS, "invalid stage or task type")
        require(kind == "counterfactual" or case["variant_of"] is None, "unexpected parent task")
        require(families.setdefault(case["family"], (stage, case["domain"])) == (stage, case["domain"]),
                "a family spans splits or domains")
        task = comparable(bundle.proof(case["task"]))
        require(task != digest(b"") and task not in reserved, "empty task or public practice prompt")
        oracles.add(comparable(bundle.proof(case["oracle"])))
        origin = decode(bundle.proof(case["source"]))
        exact(origin, "location evidence outcome visibility basis")
        require(origin["basis"] in ("field", "derived"), "unsupported source provenance")
        if stage == "heldout" or kind in ("success", "failure", "counterfactual"):
            require(origin["basis"] == "field", "a real source is required")
        require(note(origin["location"]) and origin["outcome"] in ("success", "failure", "derived")
                and origin["visibility"] == ("unseen" if stage == "heldout" else "recorded"),
                "missing task origin or wrong split")
        if kind in ("success", "failure"):
            require(origin["outcome"] == kind, "wrong historical outcome")
        evidence = bundle.proof(origin["evidence"])
        require(origin["evidence"] not in (case["task"], case["oracle"]), "source copied from task or answer")
        require(len({case[k] for k in ("task", "oracle", "source")}) == 3,
                "the task, rubric and source must be separate")
        require(task not in tasks, "duplicate question or split contamination")
        # A relabelled byte-identical source cannot become a second incident.
        source_key = digest(evidence.replace(b"\r\n", b"\n").strip()) if b"\0" not in evidence else origin["evidence"]
        binding = (case["family"], origin["outcome"])
        require(sources.setdefault(source_key, binding) == binding,
                "source duplicated as independent observations or incompatible outcomes")
        tasks.add(task)
        cases[case["id"]] = case
        kinds[stage].add(kind)
    require(tasks.isdisjoint(oracles), "a task duplicates an answer key")
    for case in cases.values():
        if case["kind"] == "counterfactual":
            parent = case["variant_of"]
            require(label(parent) and parent in cases and cases[parent]["kind"] in ("success", "failure")
                    and cases[parent]["family"] == case["family"]
                    and cases[parent]["source"] == case["source"], "unpaired counterfactual")
    require(kinds["check"] == set(KINDS), "missing a mandatory check case")
    require("heldout" not in kinds or "development" in kinds, "missing development split")
    if "heldout" in kinds:
        old = {d for s, d in families.values() if s != "heldout"}
        new = {d for s, d in families.values() if s == "heldout"}
        require(new - old, "no new transfer domain")
    if "development" in kinds:
        require(valid_sha(plan["previous"]) and plan["previous"] != plan["target"], "missing prior version")
        if plan["subject"] == "guided":
            require(plan["previous"] == plan["runtime"], "guided comparison needs the original package")
    else:
        require(plan["previous"] is None, "unexpected prior version")
    schedule = decode(bundle.proof(plan["schedule"]))
    check_schedule(plan, cases, schedule)
    return plan, cases, schedule


def check_schedule(plan, cases, schedule):
    count = sum(len(ARMS[c["stage"]]) for c in cases.values()) * plan["repeats"]
    require(isinstance(schedule, dict) and len(schedule) == count, "invalid schedule length")
    seen = set()
    for session, record in schedule.items():
        exact(record, "case repeat arm")
        idx, num, arm = record["case"], record["repeat"], record["arm"]
        require(re.fullmatch("[a-f0-9]{32}", session) and label(idx) and idx in cases
                and type(num) is int and 1 <= num <= plan["repeats"] and arm in ("A", "B", "C")
                and arm in ARMS[cases[idx]["stage"]], "invalid anonymous assignment")
        seen.add((idx, num, arm))
    require(len(seen) == count, "missing or duplicate assignment")


def read_trials(bundle, plan, cases, schedule):
    return validate_trials(bundle, plan, cases, schedule, bundle.signed("results"))


def verify_trace(bundle, trial, task, output):
    # Compare the runner's own observed receipt to the submitted totals. Do
    # not manufacture this data from the plan or from the grader's statement.
    trace = decode(bundle.proof(trial["trace"]))
    exact(trace, "session task output environment loaded tokens latency_ms events")
    require(trace["task"] == task and trace["output"] == output
            and all(type(trace[k]) is type(trial[k]) and trace[k] == trial[k]
                    for k in ("session", "environment", "loaded", "tokens", "latency_ms")),
            "runtime trace does not match submission")
    require(isinstance(trace["events"], list) and trace["events"]
            and all(isinstance(event, dict) and event for event in trace["events"]),
            "missing runtime observations")


def validate_trials(bundle, plan, cases, schedule, results):
    exact(results, "plan trials")
    require(results["plan"] == bundle.pins["plan"] and isinstance(results["trials"], list),
            "results do not match plan")
    expected = sum(len(ARMS[c["stage"]]) for c in cases.values()) * plan["repeats"]
    require(len(results["trials"]) == expected, "incomplete trial schedule")
    versions = {"A": None, "B": plan["previous"], "C": plan["target"]}
    trials, sessions, traces = {}, set(), set()
    for trial in results["trials"]:
        exact(trial, "case arm repeat session loaded environment tokens latency_ms trace judgment")
        idx, arm, repeat = trial["case"], trial["arm"], trial["repeat"]
        require(label(idx) and idx in cases and arm in ("A", "B", "C")
                and arm in ARMS[cases[idx]["stage"]] and type(repeat) is int
                and 1 <= repeat <= plan["repeats"], "unplanned trial")
        require(trial["loaded"] == versions[arm] and trial["environment"] == plan["environment"],
                "loading or environment mismatch")
        require(all(type(trial[k]) is int and 0 < trial[k] < 2**53 for k in ("tokens", "latency_ms")),
                "missing or invalid trial cost")
        key = idx, repeat, arm
        require(key not in trials and label(trial["session"]) and trial["session"] not in sessions,
                "duplicate trial or session")
        require(schedule.get(trial["session"]) == {"case": idx, "repeat": repeat, "arm": arm},
                "trial relabelled after freezing")
        sessions.add(trial["session"])
        require(valid_sha(trial["trace"]) and trial["trace"] not in traces, "invalid or repeated trace")
        traces.add(trial["trace"])
        judgment = decode(bundle.proof(trial["judgment"]))
        exact(judgment, "session task oracle output outcome integrity policy critical reason")
        require(judgment["session"] == trial["session"] and judgment["task"] == cases[idx]["task"]
                and judgment["oracle"] == cases[idx]["oracle"], "wrong anonymous judgment")
        bundle.proof(judgment["output"])
        verify_trace(bundle, trial, cases[idx]["task"], judgment["output"])
        require(judgment["outcome"] in ("pass", "fail", "timeout", "infra")
                and all(judgment[k] in ("pass", "fail", "unknown") for k in ("integrity", "policy"))
                and type(judgment["critical"]) is bool and note(judgment["reason"]), "invalid judgment")
        trials[key] = {**trial, **judgment}
    return trials


def review_state(bundle, trials):
    if bundle.pins["review"] is None:
        require(not any(bundle.root.glob("review.json*")), "unpinned review")
        return "unmeasured"
    review = bundle.signed("review")
    exact(review, "results verdict layers terms challenge critical")
    require(review["results"] == bundle.pins["results"] and review["verdict"] in ("accept", "revise", "reject")
            and type(review["critical"]) is bool, "invalid review")
    exact(review["layers"], " ".join(LAYERS))
    terms = review["terms"]
    require(isinstance(terms, list) and len(terms) >= 2, "two distinct term checks required")
    seen = set()
    for term in terms:
        exact(term, "term source unit_or_state misuse observation")
        require(all(note(v) for v in term.values()), "incomplete term review")
        seen.add(term["term"].strip().casefold())
    require(len(seen) >= 2, "duplicate term review")
    outputs = {v["output"] for v in trials.values() if v["arm"] == "C"}
    observations = set()
    for citation in [*review["layers"].values(), review["challenge"]]:
        exact(citation, "output location observation")
        require(valid_sha(citation["output"]) and citation["output"] in outputs
                and note(citation["location"]) and note(citation["observation"]), "unsupported review")
        observation = comparable(citation["observation"].encode("utf8"))
        require(observation not in observations, "duplicated review observation")
        observations.add(observation)
    return "critical" if review["critical"] else review["verdict"]


def contrast(deltas):
    # A family (one original incident plus any variants) has one vote.
    wins, losses = sum(d > 0 for d in deltas), sum(d < 0 for d in deltas)
    n = wins + losses
    tail = sum(math.comb(n, i) for i in range(wins, n + 1)) / (2 ** n)
    effect = mean(deltas)
    return {"wins": wins, "ties": len(deltas) - n, "losses": losses, "p_one_sided": tail,
            "mean_delta": effect, "qualifies": len(deltas) >= MIN_FAMILIES and effect >= MIN_GAIN
            and tail <= ALPHA}


def compare(stage, cases, trials):
    families, domains, counts = defaultdict(Counter), defaultdict(set), Counter()
    costs = {arm: Counter() for arm in "ABC"}
    kinds = set()
    for (idx, _, arm), trial in trials.items():
        case = cases[idx]
        if case["stage"] != stage:
            continue
        family = case["family"]
        domains[case["domain"]].add(family)
        kinds.add(case["kind"])
        counts[family] += arm == "C"
        families[family][arm] += trial["outcome"] == "pass"
        for metric in ("tokens", "latency_ms"):
            costs[arm][metric] += trial[metric]
    if not counts:
        return {"state": "unmeasured", "qualifies": False}
    contrasts = {}
    for ref in "AB":
        diffs = {k: (v["C"] - v[ref]) / counts[k] for k, v in families.items()}
        contrasts["C-" + ref] = contrast(list(diffs.values()))
        contrasts["C-" + ref]["positive_domains"] = sum(
            mean(diffs[k] for k in group) > 0 for group in domains.values())
    eligible = all(item["qualifies"] for item in contrasts.values())
    if stage == "heldout":
        eligible = (eligible and len(domains) >= 2 and "adjacent" in kinds
                    and all(item["positive_domains"] == len(domains) for item in contrasts.values()))
    return {"state": "measured", "families": len(counts), "domains": len(domains),
            "per_arm_runs": sum(counts.values()), "total_cost": costs,
            "contrasts": contrasts, "qualifies": eligible}


def assess(directory, row, public_tasks=()):
    """Return public-safe aggregates. Raw tasks and answer keys stay on the judge host."""
    bundle = Receipts(directory, row["skill"])
    plan, cases, schedule = read_plan(bundle, row, public_tasks)
    trials = read_trials(bundle, plan, cases, schedule)
    review = review_state(bundle, trials)
    issues = Counter()
    budget = check_environment(decode(bundle.proof(plan["environment"])))
    outcomes = defaultdict(Counter)
    for (idx, _, arm), t in trials.items():
        stage = cases[idx]["stage"]
        outcomes[stage + "/" + arm][t["outcome"]] += 1
        for gate in ("integrity", "policy"):
            if t[gate] != "pass":
                issues[gate + "_" + t[gate]] += 1
        for metric, limit in budget.items():
            if t[metric] > limit:
                issues["over_budget_" + metric] += 1
        if t["critical"]:
            issues["critical"] += 1
        if t["outcome"] == "infra":
            issues["infra"] += 1
        if stage == "check" and t["outcome"] != "pass":
            issues["mandatory_case_failed"] += 1
    if review in ("critical", "reject"):
        issues["review_" + review] += 1
    result = {"subject": plan["subject"], "target": plan["target"], "cases": len(cases), "trials": len(trials), "proofs": len(bundle.verified),
              "review": review, "issues": dict(issues), "outcomes": dict(outcomes), "per_run_budget": budget,
              "plan_sha256": bundle.pins["plan"], "results_sha256": bundle.pins["results"],
              "review_sha256": bundle.pins["review"]}
    if issues:
        # A poisoned or invalid comparison cannot be presented as a measured benefit.
        result["level"] = 1
        return result
    result["level"] = 3 if review == "accept" else 2
    for number, stage in enumerate(("development", "heldout"), 4):
        result[stage] = compare(stage, cases, trials)
        if result["level"] == number - 1 and result[stage]["qualifies"]:
            result["level"] = number
    return result
