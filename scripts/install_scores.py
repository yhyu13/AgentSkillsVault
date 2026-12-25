#!/usr/bin/env python3
"""Preview per-category install ranking. Selection is not a quality score.

v2 uses the static checklist plus the existing policy adjustments only for
version-matched evidence. MIXED, errors, timeouts and missing data are neutral.
The live manifest explicitly requests v1 until the migration is reviewed.
Use --rubric v1 to reproduce historical decisions, including name-only joins.
For decision traces and paired outcomes see docs/skill-capacity-audit/evaluation-v2.md.
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from check_manifest import is_nested_payload

HERE = Path(__file__).resolve().parent
VAULT = HERE.parent
SCORER = VAULT / "docs" / "skill-capacity-audit" / "score_skills.py"
BEHAVIORAL = VAULT / "docs" / "skill-capacity-audit" / "2026-11-18-trigger-merged.json"
QUALITY = VAULT / "docs" / "skill-capacity-audit" / "2026-11-18-quality-ledger.json"

PASS_BONUS = 1.0
ABSTAIN_PENALTY = -1.0
# A WRONG verdict means it fired on a prompt it should not have — as damaging as
# never firing at all, so it takes the same penalty. TIMEOUT is neutral: no
# evidence either way, and the run itself is what failed.
WRONG_PENALTY = -1.0
QUALITY_PIVOT = 8.0
QUALITY_CLAMP = 1.0


def run_capacity_scorer(root: Path, args) -> list[dict]:
    """Run the capacity scorer and return its rows."""
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "scores"
        cmd = [sys.executable, str(SCORER), "--root", str(root), "--recursive",
               "--out", str(out), "--date", "install-scores", "--rubric", args.rubric]
        if args.rubric == "v2":
            cmd.extend(["--behavioral", args.behavioral, "--quality", args.quality])
        proc = subprocess.run(
            cmd, timeout=180,
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if proc.returncode != 0:
            sys.stderr.write(proc.stdout + proc.stderr)
            raise SystemExit(f"score_skills.py failed (exit {proc.returncode})")
        csvs = sorted(out.glob("*-capacity-scores.csv"))
        if not csvs:
            raise SystemExit("score_skills.py wrote no scores csv")
        with csvs[-1].open(encoding="utf-8-sig") as fh:
            return list(csv.DictReader(fh))


def load_evidence(path: Path, key_set: set[str], what: str) -> dict[str, dict]:
    if not path.is_file():
        print(f"warning: {what} evidence not found at {path} — ranking on capacity only",
              file=sys.stderr)
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("entries") or data.get("results") or data
    if isinstance(entries, dict):
        entries = [{"skill": k, **v} for k, v in entries.items()]
    table = {}
    for e in entries:
        name = e.get("skill") or e.get("name")
        if name:
            table[name] = e
    matched = sum(1 for n in table if n in key_set)
    print(f"note: {what} evidence covers {matched} of {len(key_set)} skills", file=sys.stderr)
    return table


def _parts(rel_path: str) -> list[str]:
    return [p for p in rel_path.replace("\\", "/").split("/") if p]


def band_of(rel_path: str) -> str:
    for p in _parts(rel_path):
        if p.startswith("tier") and p[4:].isdigit():
            return p
    return ""


def category_of(rel_path: str) -> str:
    parts = _parts(rel_path)
    # `SKILL/<category>/tier<N>/<leaf>` — take the segment right before tierN so
    # an absolute path (store or vault root) does not leak into the category.
    for i, p in enumerate(parts):
        if p.startswith("tier") and p[4:].isdigit() and i > 0:
            return parts[i - 1]
    if "SKILL" in parts and len(parts) > parts.index("SKILL") + 1:
        return parts[parts.index("SKILL") + 1]
    return ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(VAULT / "SKILL"),
                    help="tree to score (default: SKILL/)")
    ap.add_argument("--rubric", choices=("v1", "v2"), default="v2")
    ap.add_argument("--behavioral", default=str(BEHAVIORAL))
    ap.add_argument("--quality", default=str(QUALITY))
    ap.add_argument("--json", action="store_true", help="emit JSON lines")
    ap.add_argument("--out", default="", help="write csv here instead of stdout")
    args = ap.parse_args()

    root = Path(args.root)
    if not root.is_dir():
        raise SystemExit(f"error: {root} is not a directory")

    rows = run_capacity_scorer(root, args)
    if args.rubric == "v1":
        names = {r["skill"] for r in rows}
        behavioral = load_evidence(Path(args.behavioral), names, "behavioural")
        quality = load_evidence(Path(args.quality), names, "quality")

    out_rows = []
    for r in rows:
        name = r["skill"]
        rel = Path(r["path"]).as_posix()
        local = Path(r["path"]).relative_to(root).as_posix()
        if is_nested_payload(local) or "examples" in _parts(local):
            continue
        capacity = float(r["score"])
        if args.rubric == "v1":
            verdict = (behavioral.get(name, {}).get("verdict") or "").upper()
            qval = quality.get(name, {}).get("quality")
        else:
            verdict = r["routing_verdict"]
            qval = r["quality"] or None
        try:
            qval = float(qval) if qval is not None else None
        except (TypeError, ValueError):
            qval = None

        select = capacity
        if verdict == "PASS":
            select += PASS_BONUS
        elif verdict in ("ABSTAIN", "WRONG"):
            select += (ABSTAIN_PENALTY if verdict == "ABSTAIN" else WRONG_PENALTY)
        if qval is not None:
            select += max(-QUALITY_CLAMP, min(QUALITY_CLAMP, qval - QUALITY_PIVOT))

        out_rows.append({
            "skill": name,
            "rubric": args.rubric,
            "routing_state": r.get("routing_state", "legacy"),
            "quality_state": r.get("quality_state", "legacy"),
            "package_sha256": r.get("package_sha256", ""),
            "category": category_of(rel),
            "band": band_of(rel),
            "path": rel,
            "capacity": round(capacity, 2),
            "behavioral": verdict,
            "quality": "" if qval is None else round(qval, 2),
            "select": round(select, 2),
        })

    if not out_rows:
        ap.error("no installable skills")
    out_rows.sort(key=lambda r: (r["category"], -r["select"], r["skill"]))

    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out_rows[0].keys()))
            w.writeheader()
            w.writerows(out_rows)
        print(f"scores written: {len(out_rows)} rows -> {args.out}", file=sys.stderr)
        return 0

    if args.json:
        for r in out_rows:
            print(json.dumps(r, ensure_ascii=False))
        return 0

    print(f"Selection preview ({args.rubric}). See score_skills.py --explain for evidence.")
    print(f"{'category':<22}{'skill':<34}{'band':>6}{'cap':>7}{'beh':>9}{'q':>6}{'select':>8}")
    for r in out_rows:
        print(f"{r['category']:<22}{r['skill']:<34}{r['band']:>6}{r['capacity']:>7}"
              f"{r['behavioral'] or '-':>9}{r['quality'] if r['quality'] != '' else '-':>6}{r['select']:>8}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
