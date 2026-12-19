#!/usr/bin/env python3
"""Deterministic lexical smoke test for the hub front-door descriptions.

This is a fast regression check, not a substitute for a model-based routing eval.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

STOP = {"a","an","and","are","as","at","be","before","for","from","in","into","is","it","my","of","on","or","the","this","to","with","your","use","not","when","what","how","that","these","those","an","by","can","do","does","has","have","i","if","its","so","than","then","they","we","will","you"}

def tokens(text: str) -> set[str]:
    latin = {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2 and t not in STOP}
    cjk = set(re.findall(r"[一-鿿]", text))
    return latin | cjk

def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--catalog", default=str(Path(__file__).resolve().parents[1] / "docs" / "skill-consolidation" / "hub-catalog.json"))
    p.add_argument("--prompts", default=str(Path(__file__).resolve().parents[1] / "docs" / "skill-consolidation" / "trigger-prompts.json"))
    p.add_argument("--out", default=None)
    p.add_argument("--threshold", type=float, default=0.15)
    args = p.parse_args()
    catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    prompts = json.loads(Path(args.prompts).read_text(encoding="utf-8"))
    docs = {}
    for hub in catalog["hubs"]:
        text = " ".join([hub["id"].replace("-", " "), hub["title"], hub["description"], hub["use_when"]])
        docs[hub["id"]] = tokens(text)
    results = []
    correct = 0
    for case in prompts:
        q = tokens(case["prompt"])
        scored = []
        for hub_id, doc in docs.items():
            overlap = len(q & doc)
            # Normalize slightly so long hubs do not win by sheer vocabulary size.
            score = overlap / math.sqrt(max(len(doc), 1)) if overlap else 0.0
            scored.append((score, overlap, hub_id))
        scored.sort(reverse=True)
        best = scored[0]
        abstain = best[0] < args.threshold
        chosen = "__none__" if abstain else best[2]
        ok = (case["expected_hub"] == "__none__" and abstain) or (chosen == case["expected_hub"])
        correct += int(ok)
        results.append({
            "id": case["id"],
            "prompt": case["prompt"],
            "expected_hub": case["expected_hub"],
            "chosen_hub": chosen,
            "correct": ok,
            "top3": [{"hub": s[2], "score": round(s[0], 3), "overlap": s[1]} for s in scored[:3]],
        })
    accuracy = correct / len(prompts) if prompts else 0
    negatives = [c for c in prompts if c["expected_hub"] == "__none__"]
    false_positives = sum(1 for r in results if r["expected_hub"] == "__none__" and r["chosen_hub"] != "__none__")
    report = {"total": len(prompts), "correct": correct, "accuracy": round(accuracy, 3),
              "negatives": len(negatives), "false_positives_on_negatives": false_positives,
              "abstention_threshold": args.threshold, "results": results}
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"lexical routing accuracy: {correct}/{len(prompts)} = {accuracy:.1%}")
    for r in results:
        if not r["correct"]:
            print(f"  MISS {r['id']} expected={r['expected_hub']} got={r['chosen_hub']} :: {r['prompt']}")
    if negatives:
        print(f"  negatives: {len(negatives)}, false_positives: {false_positives}")
    return 0 if accuracy >= 0.80 else 1

if __name__ == "__main__":
    sys.exit(main())
