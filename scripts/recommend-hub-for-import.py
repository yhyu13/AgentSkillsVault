#!/usr/bin/env python3
"""F4: recommend a hub for each staged coarse-vault skill."""
from __future__ import annotations
import argparse, json, math, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STOP = {"the","and","for","with","use","when","from","that","this","your","into","not","are","you","can","will","without","before","after","a","an","of","to","in","on","or","is","it","by","as","be","or"}


def tokens(text: str) -> set[str]:
    latin = {t for t in re.findall(r"[a-z0-9]+", text.lower()) if len(t) > 2 and t not in STOP}
    cjk = set(re.findall(r"[\u4e00-\u9fff]", text))
    return latin | cjk


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--compile-plan", default=str(ROOT / "docs" / "coarse-vault" / "compile-plan.json"))
    ap.add_argument("--catalog", default=str(ROOT / "docs" / "skill-consolidation" / "hub-catalog.json"))
    ap.add_argument("--out", default=str(ROOT / "docs" / "coarse-vault" / "hub-recommendations.json"))
    args = ap.parse_args()
    plan = json.loads(Path(args.compile_plan).read_text(encoding="utf-8"))
    catalog = json.loads(Path(args.catalog).read_text(encoding="utf-8"))
    hubs = []
    for hub in catalog["hubs"]:
        text = " ".join([hub["id"].replace("-", " "), hub.get("title", ""), hub.get("description", ""), hub.get("use_when", "")])
        hubs.append((hub["id"], tokens(text)))
    results = []
    for item in plan.get("items", []):
        if item.get("action") not in {"staged", "would-stage"}:
            continue
        q = tokens(" ".join([item.get("name", ""), item.get("description", "")]))
        scored = []
        for hub_id, htok in hubs:
            overlap = len(q & htok)
            score = overlap / math.sqrt(max(1, len(q))) if overlap else 0.0
            scored.append({"hub": hub_id, "score": round(score, 3), "overlap": overlap})
        scored.sort(key=lambda x: (x["score"], x["overlap"]), reverse=True)
        top = scored[0] if scored else {"hub": None, "score": 0, "overlap": 0}
        results.append({
            "name": item.get("name"),
            "source": item.get("source"),
            "recommended_hub": top["hub"],
            "score": top["score"],
            "confidence": "high" if top["score"] >= 0.55 else "medium" if top["score"] >= 0.35 else "low",
            "alternatives": scored[1:4],
            "note": "Heuristic recommendation; human/agent review still required before promotion.",
        })
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"count": len(results), "recommendations": results}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"count": len(results), "recommendations": [{"name": r["name"], "hub": r["recommended_hub"], "score": r["score"]} for r in results]}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
