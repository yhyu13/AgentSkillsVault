#!/usr/bin/env python3
"""Static Skill audit. v2 reports independently verifiable signals and evidence
states. --rubric v1 reproduces the historical capacity score for distribution.
See evaluation-v2.md for interpretation, review and paired experiments.
"""
import argparse
import csv
import fnmatch
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import capacity_v2 as v2  # noqa: E402
import eval_evidence as evidence  # noqa: E402
from render_report import render  # noqa: E402
sys.path.pop(0)

FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.S)
PAYLOAD_DIRS = ("references", "scripts", "templates", "assets", "examples",
                "docs", "commands", "kit", "workflows", "agents")
TRIGGER_CUES = ("use when", "use this when", "use this skill when", "trigger",
                "触发", "适用", "什么时候", "when the user", "invoked when")
PLACEHOLDER_RE = re.compile(
    r"\b(TODO|FIXME|TBD|XXX|WIP|coming soon|to be written|placeholder)\b"
    r"|待补充|待完善|占位|未实现", re.I)
MD_LINK_RE = re.compile(r"\]\(([^)\s]+)")
CODE_PATH_RE = re.compile(
    r"`((?:references|scripts|templates|assets|examples|docs|commands|kit|"
    r"workflows|agents)/[A-Za-z0-9_.\-\u4e00-\u9fff/]+)`")
BARE_PATH_RE = re.compile(
    r"(?<![\w/])((?:references|scripts|templates|assets|examples|docs|"
    r"commands|kit|workflows|agents)/[A-Za-z0-9_.\-\u4e00-\u9fff]+(?:/[A-Za-z0-9_.\-\u4e00-\u9fff]+)*)")
SCRIPT_EXT = (".py", ".sh", ".bash", ".mjs", ".js", ".ts", ".ps1", ".rb")


def read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def parse_frontmatter(text: str):
    m = FRONTMATTER_RE.match(text)
    if not m:
        # no YAML frontmatter -> whole file is body (and the contract is broken)
        return {}, text
    block = m.group(1)
    body = text[m.end():]
    data = {}
    key = None
    buf = []
    for line in block.splitlines():
        if re.match(r"^[A-Za-z_][\w\-]*:", line):
            if key:
                data[key] = " ".join(buf).strip().strip('"\'')
            k, _, v = line.partition(":")
            key = k.strip()
            buf = [v.strip()]
        elif key:
            buf.append(line.strip())
    if key:
        data[key] = " ".join(buf).strip().strip('"\'')
    return data, body


def collect_refs(text: str):
    refs = set()
    for m in MD_LINK_RE.finditer(text):
        t = m.group(1).strip()
        if t.startswith(("http://", "https://", "#", "mailto:")):
            continue
        t = t.strip("<>")
        if "://" in t:          # autolink with angle brackets / bare URL
            continue
        refs.add(t.split("#")[0])
    for rx in (CODE_PATH_RE, BARE_PATH_RE):
        for m in rx.finditer(text):
            refs.add(m.group(1))
    cleaned = set()
    for r in refs:
        # Sentence punctuation is not part of the path. Windows may silently
        # tolerate trailing dots/spaces, but Linux runners do not.
        r = r.rstrip(".,;:!?")
        if r and not r.startswith(("~", "/", "$")) and "://" not in r:
            cleaned.add(r)
    return cleaned


ALLOW_FILE = Path(__file__).resolve().parent / "refs-allow.txt"


def load_allow(path: Path = None):
    """<skill>|<fnmatch pattern>|<reason>; skill '*' matches every skill."""
    p = Path(path) if path else ALLOW_FILE
    rules = []
    if not p.is_file():
        return rules
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("|")
        if len(parts) < 2:
            continue
        rules.append((parts[0].strip(), parts[1].strip(),
                      (parts[2].strip() if len(parts) > 2 else "")))
    return rules


BEHAVIOURAL_TAGS = {"PASS": "tested-pass", "WRONG": "tested-wrong",
                   "ABSTAIN": "tested-abstain", "TIMEOUT": "timeout",
                   "ERROR": "error"}


def load_behavioral(path) -> dict:
    """skill -> behavioural tag, from a trigger_sweep `run` results file.

    A static score says the package is shaped right.  It says nothing about
    whether the model ever picks the skill, so the two are recorded side by
    side instead of folded into one number (SKILL_CANDIDATES.md #73).
    """
    if not path:
        return {}
    p = Path(path)
    if not p.is_file():
        raise SystemExit("behavioural file not found: %s" % p)
    blob = json.loads(p.read_text(encoding="utf-8"))
    out = {}
    for row in blob.get("results", []):
        name = row.get("skill")
        if name:
            out[name] = BEHAVIOURAL_TAGS.get(row.get("verdict"), "untested")
    return out


def behavioural_tag(skill: str, beh: dict, tiers: dict) -> str:
    tag = beh.get(skill, "untested")
    if tag == "untested":
        tag = {"B": "hidden", "C": "vault-only"}.get(tiers.get(skill), tag)
    return tag


def load_quality(path) -> dict:
    """skill -> {"quality": float, "verdict": str}, from a quality ledger.

    Capacity is what this file measures; quality is what an independent review
    found.  Keeping them apart is the point: a structurally perfect package
    that a reviewer rated 6.1 must not look identical to a 9.2.
    """
    if not path:
        return {}
    f = Path(path)
    if not f.is_file():
        raise SystemExit("quality ledger not found: %s" % f)
    blob = json.loads(f.read_text(encoding="utf-8"))
    return {e["skill"]: {"quality": e.get("quality"),
                         "verdict": (e.get("verdict") or "").strip()}
            for e in blob.get("entries", []) if e.get("skill")}


def load_tiers(path) -> dict:
    """skill -> A|B|C visibility tier.

    Only tier-A skills are on the model's auto-selection surface, so an
    unmeasured tier-B skill is not a gap: the harness is never allowed to pick
    it.  Without this, every hidden skill reads as "untested" evidence.
    """
    if not path:
        return {}
    f = Path(path)
    if not f.is_file():
        return {}
    out = {}
    for line in f.read_text(encoding="utf-8").splitlines():
        if "|" in line and not line.startswith("#"):
            name, tier = line.split("|", 1)
            out[name.strip()] = tier.strip()
    return out


def is_allowed(skill: str, ref: str, rules):
    for sk, pat, _reason in rules:
        if sk not in ("*", skill):
            continue
        if fnmatch.fnmatch(ref, pat) or fnmatch.fnmatch(ref.rstrip("/"), pat):
            return True
    return False


def audit(skill_dir: Path, vault_dir: Path = None, vault_rel: str = None, allow=(), rubric="v2"):
    if rubric == "v2":
        return v2.analyze(skill_dir, parse_frontmatter, collect_refs,
                          lambda ref: is_allowed(skill_dir.name, ref, allow))
    if rubric != "v1":
        raise ValueError("unknown rubric")
    # v1 is frozen so historical reports, installation and tiering are reproducible.
    skill_md = skill_dir / "SKILL.md"
    raw = read_text(skill_md)
    fm, body = parse_frontmatter(raw)
    name = (fm.get("name") or "").strip()
    desc = (fm.get("description") or "").strip()
    lower_desc = desc.lower()

    # --- A. contract & metadata (0-3)
    a = 0.0
    a += 1.0 if fm else 0.0
    a += 0.5 if name and name == skill_dir.name else 0.0
    a += 0.5 if (fm.get("version") or (fm.get("metadata") or "")) else 0.0
    a += 0.5 if len(desc) >= 80 else (0.25 if len(desc) >= 30 else 0.0)
    a += 0.5 if any(c in lower_desc for c in TRIGGER_CUES) else 0.0
    a = min(a, 3.0)

    # --- B. instruction depth (0-2)
    b = 0.0
    blen = len(body)
    b += 0.7 if blen >= 1500 else (0.35 if blen >= 600 else 0.0)
    b += 0.7 if blen >= 4000 else 0.0
    headings = len(re.findall(r"^#{1,6}\s", body, re.M))
    b += 0.3 if headings >= 3 else 0.0
    b += 0.3 if body.count("```") >= 4 else 0.0
    b = min(b, 2.0)

    # --- C. payload richness (0-2)
    c = 0.0
    subdirs = {p.name for p in skill_dir.iterdir() if p.is_dir()}
    has_refs = "references" in subdirs
    has_scripts = "scripts" in subdirs
    has_other = bool(subdirs & {"templates", "assets", "examples", "docs",
                                 "commands", "kit", "workflows", "agents"})
    c += 0.5 if has_refs else 0.0
    c += 0.5 if has_scripts else 0.0
    c += 0.5 if has_other else 0.0
    extra = [p for p in skill_dir.rglob("*") if p.is_file() and p.name != "SKILL.md"]
    c += 0.5 if len(extra) >= 5 else (0.25 if len(extra) >= 2 else 0.0)
    c = min(c, 2.0)

    # --- D. link integrity (0-2)
    refs = collect_refs(body)
    broken = []
    allowed_refs = []
    broken_resolvable_in_vault = []
    for r in sorted(refs):
        cand = skill_dir / r
        if not cand.exists():
            # tolerate ./ and trailing punctuation
            alt = skill_dir / r.lstrip("./")
            if not alt.exists():
                if allow and is_allowed(skill_dir.name, r, allow):
                    allowed_refs.append(r)
                    continue
                broken.append(r)
                if vault_dir is not None and vault_rel is not None:
                    vp = vault_dir / vault_rel
                    if vp is not None and (vp / r.lstrip("./")).exists():
                        broken_resolvable_in_vault.append(r)
    ratio = (len(broken) / len(refs)) if refs else 0.0
    d = 2.0 * (1.0 - ratio)
    if refs and not broken:
        d = min(d + 0.0, 2.0)
    d = max(0.0, min(d, 2.0))

    # --- E. hygiene / executability (0-1)
    e = 0.0
    placeholder = bool(PLACEHOLDER_RE.search(body))
    scripts = [p for p in skill_dir.rglob("*")
               if p.is_file() and p.suffix.lower() in SCRIPT_EXT]
    stub_scripts = [p for p in scripts if p.stat().st_size < 120]
    real_scripts = len([p for p in scripts if p.stat().st_size >= 120])
    e += 0.0 if placeholder else 0.5
    e += 0.5 if real_scripts >= 1 else 0.0
    e = min(e, 1.0)

    score = round(a + b + c + d + e, 2)

    norm = re.sub(r"\s+", " ", body.strip().lower())
    body_hash = hashlib.md5(norm.encode("utf-8", "replace")).hexdigest()

    return {
        "skill": skill_dir.name,
        "path": str(skill_dir),
        "score": score,
        "A_contract": round(a, 2),
        "B_depth": round(b, 2),
        "C_payload": round(c, 2),
        "D_links": round(d, 2),
        "E_hygiene": round(e, 2),
        "frontmatter": bool(fm),
        "name_matches_dir": bool(name) and name == skill_dir.name,
        "desc_chars": len(desc),
        "body_chars": blen,
        "headings": headings,
        "code_blocks": body.count("```") // 2,
        "extra_files": len(extra),
        "refs_checked": len(refs),
        "broken_refs": len(broken),
        "broken_list": "; ".join(broken[:6]),
        "broken_resolvable_in_vault": len(broken_resolvable_in_vault),
        "placeholder_markers": placeholder,
        "scripts": len(scripts),
        "real_scripts": real_scripts,
        "stub_scripts": len(stub_scripts),
        "payload_dirs": ",".join(sorted(subdirs & set(PAYLOAD_DIRS))),
        "body_hash": body_hash,
        "license": (fm.get("license") or "")[:40],
        "version": (fm.get("version") or "")[:20],
    }


def padding_probe(row, allow):
    """An unchanged score must survive a real file edit, not a mocked length."""
    source = Path(row["path"])
    old = audit(source, allow=allow, rubric="v1")
    with tempfile.TemporaryDirectory() as directory:
        target = Path(directory) / source.name
        shutil.copytree(source, target, symlinks=True, ignore=shutil.ignore_patterns(*v2.NOISE_NAMES))
        entry = target / "SKILL.md"
        if entry.is_symlink():
            raise ValueError("refusing to pad a symlink")
        padding = "\n\n# A\n## B\n### C\n" + "啊" * 5000 + "\n" + "```\n" * 4
        with entry.open("ab") as handle:
            handle.write(padding.encode("utf-8"))
        padded = audit(target, allow=allow)
        legacy = audit(target, allow=allow, rubric="v1")
    axes = sorted({axis for axis, _, _ in v2.CHECKS.values()})
    return legacy["score"] > old["score"], [axis for axis in axes if padded[axis] != row[axis]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", help="skills directory (default: recursive Vault SKILL/)")
    ap.add_argument("--rubric", choices=("v1", "v2"), default="v2")
    ap.add_argument("--explain", metavar="SKILL", help="one v2 review card as JSON on stdout")
    ap.add_argument("--run-unittest", metavar="PATH",
                    help="explicitly RUN one trusted package-relative Python test file, unsandboxed (60s)")
    ap.add_argument("--trial-dir", type=Path, help="paired plan, protocol, trials, evidence and proof objects")
    ap.add_argument("--vault", default="", help="vault dir (to map vault paths)")
    ap.add_argument("--out", help="write CSV + meta here (optional with --explain)")
    ap.add_argument("--date", default=date.today().isoformat())
    ap.add_argument("--check-padding", action="store_true",
                    help="append empty structure to temporary copies and fail on any v2 axis change")
    ap.add_argument("--jobs", type=int, default=min(16, os.cpu_count() or 4),
                    help="parallel workers (1 = serial)")
    ap.add_argument("--serial", action="store_true", help="force one worker")
    ap.add_argument("--self-check", action="store_true",
                    help="prove parallel == serial, exit 1 on drift")
    ap.add_argument("--recursive", action="store_true",
                    help="walk the tree (default: direct children only)")
    ap.add_argument("--allow", default="",
                    help="refs allowlist (default: refs-allow.txt beside this script)")
    ap.add_argument("--no-allow", action="store_true", help="score every ref strictly")
    ap.add_argument("--behavioral", default="",
                    help="trigger_sweep results JSON; adds a behavioural column")
    ap.add_argument("--quality", default="",
                    help="quality ledger JSON; adds quality / quality_verdict columns")
    ap.add_argument("--tiers", default=str(Path(__file__).resolve().parents[2]
                                           / "scripts" / "skill-tiers.txt"),
                    help="visibility tiers; tier-B skills are hidden, not untested")
    args = ap.parse_args()

    if not (args.out or args.explain):
        ap.error("specify --out or --explain")
    if (args.explain or args.check_padding) and args.rubric != "v2":
        ap.error("--explain and --check-padding require --rubric v2")
    if (args.trial_dir or args.run_unittest) and not args.explain:
        ap.error("--trial-dir and --run-unittest require --explain SKILL")
    if not re.fullmatch(r"[\w.-]+", args.date):
        ap.error("--date must be a filename label")
    root = Path(args.root) if args.root else HERE.parents[1] / "SKILL"
    if not root.is_dir():
        ap.error(f"not a skills directory: {root}")
    if args.rubric == "v2" and root.resolve() == (HERE.parents[1] / "SKILL").resolve():
        # Show legacy observations as history, never as a measured current version.
        args.behavioral = args.behavioral or HERE / "2026-11-18-trigger-merged.json"
        args.quality = args.quality or HERE / "2026-11-18-quality-ledger.json"
    vault = Path(args.vault) if args.vault else None
    out = Path(args.out) if args.out else None

    allow = () if args.no_allow else load_allow(args.allow or ALLOW_FILE)
    if args.rubric == "v2" and (args.recursive or not args.root):
        skills = sorted(v2.discover(root), key=lambda p: p.as_posix())
    elif args.rubric == "v2" and (root / "SKILL.md").is_file():
        skills = [root.resolve()]
    elif args.recursive or not args.root:
        skip_parts = {".git", "vendor", "docs", "TEMPLATE", "archived",
                      "node_modules", ".github"}
        skills = sorted({sm.parent for sm in root.rglob("SKILL.md")
                         if not (set(sm.relative_to(root).parts) & skip_parts)},
                        key=lambda p: p.name.lower())
    else:
        skills = sorted([p for p in root.iterdir()
                         if p.is_dir() and (p / "SKILL.md").is_file()],
                        key=lambda p: p.name.lower())

    if args.explain:
        skills = [p for p in skills if p.name == args.explain]
    if not skills:
        ap.error(f"no matching SKILL.md in {root}")
    if args.rubric == "v2":
        destination = out.resolve() if out else None
        if destination and any(destination.is_relative_to(p.resolve()) for p in skills):
            ap.error("write reports outside the packages under review")
        duplicate = [k for k, n in Counter(p.name for p in skills).items() if n > 1]
        if duplicate:
            ap.error("ambiguous skill names: " + ", ".join(duplicate))

    # vault path map (skill name -> category/name)
    vmap = {}
    if vault:
        for sm in vault.rglob("SKILL.md"):
            if ".git" in sm.parts or "vendor" in sm.parts:
                continue
            vmap.setdefault(sm.parent.name, sm.parent.relative_to(vault))

    def audit_all(jobs):
        if jobs <= 1:
            return [audit(p, vault, vmap.get(p.name), allow, args.rubric) for p in skills]
        with ThreadPoolExecutor(max_workers=jobs) as ex:
            return list(ex.map(lambda p: audit(p, vault, vmap.get(p.name), allow, args.rubric), skills))

    jobs = 1 if args.serial else max(1, args.jobs)
    rows = audit_all(jobs)

    if args.self_check:
        oracle = audit_all(1)
        if oracle != rows:
            print("SELF-CHECK FAILED: parallel != serial", file=sys.stderr)
            return 1
        print("SELF-CHECK PASS: %d skills, serial == parallel(jobs=%d)"
              % (len(oracle), jobs), file=sys.stderr)
    padding = None
    if args.check_padding:
        with ThreadPoolExecutor(max_workers=min(jobs, 4)) as pool:
            probes = list(pool.map(lambda row: padding_probe(row, allow), rows))
        padding = {"tested": len(rows), "v1_inflated": sum(raised for raised, _ in probes),
                   "v2_changed": {r["skill"]: axes for r, (_, axes) in zip(rows, probes) if axes}}
        print(json.dumps(padding, ensure_ascii=False), file=sys.stderr)
        if padding["v2_changed"]:
            return 1
    for r in rows:
        r["vault_path"] = str(vmap.get(r["skill"], ""))

    # duplicate detection on normalized body
    groups = defaultdict(list)
    for r in rows:
        groups[r["body_hash"]].append(r["skill"])
    dups = {k: v for k, v in groups.items() if len(v) > 1}
    for r in rows:
        r["duplicate_of"] = "; ".join(
            x for x in dups.get(r["body_hash"], []) if x != r["skill"])

    tiers = load_tiers(args.tiers)
    status, experiment, tests = 0, None, None
    if args.rubric == "v1":
        beh = load_behavioral(args.behavioral)
        quality = load_quality(args.quality)
        for r in rows:
            r["behavioral"] = behavioural_tag(r["skill"], beh, tiers if args.behavioral else {})
            q = quality.get(r["skill"]) or {}
            r["quality"] = q.get("quality", "")
            r["quality_verdict"] = q.get("verdict", "")
    else:
        routing = evidence.load_records(args.behavioral, "results")
        reviews = evidence.load_records(args.quality, "entries")
        for r in rows:
            evidence.attach(r, routing, reviews)
            verdict = r["routing_verdict"]
            r["behavioral"] = ("mixed" if verdict == "MIXED" else
                               BEHAVIOURAL_TAGS.get(verdict) or behavioural_tag(r["skill"], {}, tiers))
        quality = {r["skill"]: r for r in rows if r["quality_state"] == "current"}
        if args.trial_dir:
            status, experiment = evidence.paired(args.trial_dir, rows[0]["package_sha256"])
            rows[0]["task_state"] = experiment["stage"] + "/" + experiment["status"]
        if args.run_unittest:
            tests = evidence.run_tests(skills[0], args.run_unittest, rows[0]["package_sha256"], v2.snapshot)
            rows[0]["test_state"] = tests["state"]
            if tests["state"] != "passed":
                status = status or 1

    rows.sort(key=lambda r: (r["score"], r["skill"]))
    if args.explain:
        row = rows[0]
        signals = json.loads(row["signals"])
        card = {**row, "signals": signals,
                "checks": [{"id": key, "axis": axis, "question": label, "max": pts,
                            "points": pts if key in signals else 0, "evidence": signals.get(key)}
                           for key, (axis, pts, label) in v2.CHECKS.items()],
                "experiment": experiment, "unittest": tests, "padding": padding,
                "scope": "Static signals only. A missing match needs review. No task gain inferred."}
        print(json.dumps(card, indent=2, ensure_ascii=False))
        if out is None:
            return status
    out.mkdir(parents=True, exist_ok=True)
    csv_path = out / f"{args.date}-capacity-scores.csv"
    with csv_path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    meta = {
        "date": args.date,
        "rubric": args.rubric,
        "root": str(root),
        "skills": len(rows),
        "avg": round(sum(r["score"] for r in rows) / len(rows), 2),
        "median": (rows[len(rows) // 2]["score"] if args.rubric == "v1"
                   else median(r["score"] for r in rows)),
        "min": rows[0]["score"],
        "max": rows[-1]["score"],
        "dup_groups": len(dups),
        "broken_ref_skills": sum(1 for r in rows if r["broken_refs"]),
        "no_frontmatter": sum(1 for r in rows if not r["frontmatter"]),
        "name_mismatch": sum(1 for r in rows if not r["name_matches_dir"]),
        "quality": ({"reviewed": len(quality),
                     "at_or_above_9": sum(1 for q in quality.values()
                                          if (q.get("quality") or 0) >= 9),
                     # capacity is not quality: name the skills where they disagree
                     "structurally_strong_but_reviewed_below_8": sorted(
                         r["skill"] for r in rows
                         if float(r["score"]) >= 9.0 and r["quality"] != ""
                         and float(r["quality"]) < 8.0)}
                    if args.quality else "not measured"),
        "behavioral": ({k: sum(1 for r in rows if r["behavioral"] == k)
                        for k in sorted(set(r["behavioral"] for r in rows))}
                       if args.behavioral else "not measured"),
    }
    if args.rubric == "v2":
        meta.update(routing_state=dict(Counter(r["routing_state"] for r in rows)),
                    quality_state=dict(Counter(r["quality_state"] for r in rows)),
                    task_state=dict(Counter(r["task_state"] for r in rows)),
                    test_state=dict(Counter(r["test_state"] for r in rows)),
                    incomplete=[r["skill"] for r in rows if r["skipped_documents"]])
        if experiment:
            meta["experiment"] = experiment
        if tests:
            meta["unittest"] = tests
        if padding:
            meta["padding"] = padding
    (out / f"{args.date}-capacity-meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.rubric == "v2":
        report = out / f"{args.date}-capacity-audit.md"
        report.write_text("\n".join(render(meta, rows)) + "\n", encoding="utf-8")
    if not args.explain:
        print(json.dumps(meta, indent=2, ensure_ascii=False))
    return status


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, RecursionError) as error:
        print(f"Audit failed: {error}", file=sys.stderr)
        sys.exit(2)
