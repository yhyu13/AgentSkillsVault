"""Offline paired-answer blinding and scoring. No model calls."""
import argparse
import json
import secrets
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def write(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def prepare(data, folder):
    require(isinstance(data, dict) and all(nonempty(data.get(k)) for k in
            ("model", "revision", "settings")), "missing run metadata")
    pairs = data.get("pairs")
    require(isinstance(pairs, list) and pairs, "empty trial")
    key, public = {}, []
    for pair in pairs:
        require(isinstance(pair, dict) and all(nonempty(pair.get(k)) for k in
                ("id", "question", "base", "skill")), "incomplete pair")
        qid = pair["id"]
        require(qid not in key, "duplicate id")
        label = secrets.choice(("A", "B"))
        key[qid] = label
        public.append(dict(id=qid, question=pair["question"],
                           A=pair["skill" if label == "A" else "base"],
                           B=pair["base" if label == "A" else "skill"],
                           pick="", reason="", critical=None))
    folder.mkdir()
    write(folder / "judge.json", public)
    write(folder / "private.json", {"key": key, "original": public})


def score(private, reviews):
    key = private["key"]
    original = {row["id"]: row for row in private["original"]}
    require(isinstance(reviews, list) and key and set(original) == set(key)
            and len(reviews) == len(key), "missing or extra rows")
    seen = set()
    results = dict(win=0, tie=0, loss=0, critical_base=0, critical_skill=0)
    for row in reviews:
        require(isinstance(row, dict), "invalid row")
        qid = row.get("id")
        require(nonempty(qid) and qid in key and qid not in seen, "unknown or repeated id")
        seen.add(qid)
        require(all(row.get(k) == original[qid][k] for k in ("question", "A", "B")),
                "changed material: " + qid)
        pick, faults = row.get("pick"), row.get("critical")
        require(pick in ("A", "B", "tie") and nonempty(row.get("reason")),
                "missing judgment: " + qid)
        require(isinstance(faults, list) and all(x in ("A", "B") for x in faults)
                and len(faults) == len(set(faults)), "invalid critical labels")
        if len(faults) == 1:
            require(pick in ("A", "B") and pick not in faults, "critical error cannot win or tie")
        actual = key[qid]
        require(actual in ("A", "B"), "invalid mapping")
        results["tie" if pick == "tie" else "win" if pick == actual else "loss"] += 1
        for label in faults:
            results["critical_skill" if label == actual else "critical_base"] += 1
    return results


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["prepare", "score"])
    ap.add_argument("source", type=Path)
    ap.add_argument("target", type=Path)
    args = ap.parse_args()
    try:
        if args.mode == "prepare":
            prepare(read(args.source), args.target)
        else:
            print(json.dumps(score(read(args.source / "private.json"), read(args.target))))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
