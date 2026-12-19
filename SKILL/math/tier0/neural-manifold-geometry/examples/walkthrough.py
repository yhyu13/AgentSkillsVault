#!/usr/bin/env python3
"""End-to-end walkthrough: validate spec, analyze synthetic data, inspect attention geometry."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def require(cond, msg):
    if not cond:
        raise SystemExit('WALKTHROUGH FAILED: ' + str(msg))

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "examples"))

import attention_manifold as am
import check_spec as cs
import manifold as mf


def main():
    spec = json.loads((ROOT / "examples" / "spec_good.json").read_text(encoding="utf-8"))
    errors, warnings = cs.validate_spec(spec)
    require(not errors, errors)
    print(f"spec valid: errors=0 warnings={len(warnings)}")

    report = mf.analyze(ROOT / "examples" / "synthetic_population.csv", spec)
    print(f"analysis: rows={report['n_rows']} neurons={report['n_neurons']} sessions={len(report['sessions'])}")
    for c in report["contrasts"]:
        require(c["status"] == "ok", c["id"])
        if c["expected"] == "ne":
            require(c["direction_match"] is None, c["id"])
            require(c["null_consistent"] is True, c["id"])
        else:
            require(c["direction_match"] is True, c["id"])
        print(f"  {c['id']}: space={c['space']} expected={c['expected']} observed={c['observed_mean']} "
              f"p={c['permutation_p']} ratio={c.get('mean_ratio')}")
    by_id = {c["id"]: c for c in report["contrasts"]}
    require(by_id["mfc_target_compression"]["mean_ratio"] < 1.0, "check failed")
    require(by_id["mfc_target_compression_orth"]["permutation_p"] < 0.05, "check failed")
    require(by_id["mfc_target_compression_parallel"]["permutation_p"] > 0.5, "check failed")
    require(by_id["mfc_distractor_expansion"]["mean_ratio"] > 1.0, "check failed")
    require(by_id["mfc_distractor_expansion_parallel"]["permutation_p"] > 0.5, "check failed")
    require(by_id["mfc_fast_dispersion_orth"]["permutation_p"] < 0.05, "check failed")
    require(by_id["mfc_fast_dispersion_parallel"]["permutation_p"] > 0.5, "check failed")
    require(by_id["mtl_fast_dispersion_orth"]["permutation_p"] > 0.05, "check failed")
    require(report["embedding_scope"] == "session", "check failed")
    embs = report["embeddings"]
    require(len(embs) == len(report["sessions"]), "check failed")
    for emb in embs:
        require(emb["status"] == "ok", emb.get("session"))
        print(f"  embedding {emb['session']}: explained={emb['explained_variance_ratio']}")

    payload = json.loads((ROOT / "examples" / "transformer_demo.json").read_text(encoding="utf-8"))
    attn = am.analyze_attention(payload)
    print(f"attention: heads={attn['n_heads']} tokens={len(attn['tokens'])}")
    for h in attn["heads"]:
        print(f"  {h['name']}: mean_entropy={h['mean_entropy']} q_eff_rank={h['q_effective_rank']}")
    for pair in attn["head_pairs"]:
        print(f"  {pair['a']} vs {pair['b']}: angles={pair['principal_angles_deg']}")
        require(len(pair["principal_angles_deg"]) == 2 and abs(pair["principal_angles_deg"][0]) < 1e-3 and abs(pair["principal_angles_deg"][1] - 45.0) < 1e-3, pair["principal_angles_deg"])
    print("WALKTHROUGH OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
