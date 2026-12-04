import argparse
import hashlib
import json
from pathlib import Path


TRIALS = Path(__file__).with_name("pilot-trials.jsonl")


def main():
    parser = argparse.ArgumentParser(description="Materialize a synthetic runner export and its real demo proof bytes")
    parser.add_argument("directory", type=Path, help="new directory under an existing parent")
    args = parser.parse_args()
    args.directory.mkdir(exist_ok=False)
    objects = args.directory / "objects"
    objects.mkdir()
    with (args.directory / "runner-export.jsonl").open("x", encoding="utf-8", newline="\n") as export:
        for line in TRIALS.read_text(encoding="utf-8").splitlines():
            trial = json.loads(line)
            del trial["evidence_sha256"]
            aspects = {
                "trace": trial["loaded_skill"], "grader": trial["outcome"],
                "boundary": trial["integrity"], "policy": trial["policy"],
            }
            trial["proofs"] = {}
            for role, value in aspects.items():
                content = json.dumps({"scope": "SYNTHETIC", "trial_id": trial["trial_id"], "role": role, "value": value})
                payload = content.encode("utf-8")
                digest = hashlib.sha256(payload).hexdigest()
                with (objects / digest).open("xb") as handle:
                    handle.write(payload)
                trial["proofs"][f"{role}_sha256"] = digest
            print(json.dumps(trial, ensure_ascii=True, sort_keys=True), file=export)
    print("Synthetic only: 12 runner rows, 48 readable proof objects. No agent or grader was launched.")


if __name__ == "__main__":
    main()
