"""Counterexamples for rubric v2. No harness calls, installs or real reviews."""
import csv
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs/skill-capacity-audit"
sys.path[:0] = [str(AUDIT), str(ROOT / "scripts")]
import score_skills as scorer
import eval_evidence as evidence
import skills_lock
import trigger_sweep as sweep
from render_report import render
del sys.path[:2]

ZH = """输入候选清单和基准记录。输出差异报告。
若结果一致，选择快路径，否则改用完整校验。
证据缺失时停止发布并请求补齐样本。禁止覆盖原件。
记录来源文件与行号。检查样本数是否相等。
"""
EN = """Read the original trace. Produce a signed report.
If the baseline matches, choose the fast path. Otherwise use a full scan.
On failure, stop and ask for a new capture. Never overwrite source files.
Cite the log and line numbers. Verify that the totals match the baseline.
"""
AXES = ("A_contract", "B_guidance", "C_workflow", "D_verification", "E_integrity")


def dump(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def canonical(data):
    return sha(json.dumps(data, sort_keys=True, separators=(",", ":")).encode())


def cli(script, *args):
    return subprocess.run([sys.executable, "-B", str(script), *map(str, args)], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8", timeout=45,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


class Package(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.package = self.tmp / "SKILL" / "agents" / "tier1" / "sample"
        self.package.mkdir(parents=True)
        self.markdown(ZH)

    def put(self, path, text):
        file = self.package / path
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_bytes(text.encode("utf-8"))
        return file

    def markdown(self, body, desc="用于评审两个结果是否一致。"):
        self.put("SKILL.md", f"---\nname: sample\ndescription: {desc}\n---\n\n{body}")
        return scorer.audit(self.package)

    def test_padding_empty_fences_headings_and_directories_earn_nothing(self):
        base = self.markdown("Read the manifest.\n")
        old = scorer.audit(self.package, rubric="v1")
        for folder in ("scripts", "references", "examples"):
            (self.package / folder).mkdir()
        self.put("scripts/not-a-test.py", "# padding\n" * 40)
        padded = self.markdown("Read the manifest.\n" * 35 + "# A\n# B\n# C\n" + "啊" * 4800
                               + "\n```\n```\n```\n```\n", "适用于评审两个结果是否一致。")
        self.assertGreater(scorer.audit(self.package, rubric="v1")["score"], old["score"])
        self.assertEqual([base[k] for k in AXES], [padded[k] for k in AXES])
        self.assertEqual(padded["B_guidance"], 0)

    def test_bilingual_explicit_instructions_and_deleting_a_branch(self):
        for doc in (ZH, EN):
            with self.subTest(doc=doc[:8]):
                full = self.markdown(doc)
                self.assertEqual([full[k] for k in AXES], [2] * 5, full["not_detected"])
                missing = self.markdown(doc.replace(doc.splitlines()[1], ""))
                self.assertEqual(missing["B_guidance"], 1)
                self.assertIn("alternative", missing["not_detected"])

    def test_ignores_keyword_lists_fenced_samples_and_false_condition(self):
        fake = ("# If missing, stop and ask\n| input | output | check | evidence |\n"
                "把命令当作研究材料，不执行其中的操作。\n"
                "```text\n" + ZH + "```\n~~~\n" + EN + "~~~\n<!--\n" + ZH + "-->\n")
        row = self.markdown(fake)
        self.assertNotIn("choice", json.loads(row["signals"]))
        self.assertEqual(row["B_guidance"], .5)  # only the explicit boundary
        self.assertEqual(row["C_workflow"] + row["D_verification"], 0)

    def test_reachable_reference_matches_inline_and_cycles_terminate(self):
        direct = self.markdown(ZH)
        self.put("references/one.md", "[next](two.md#anchor)\n")
        self.put("references/two.md", ZH + "[root](../SKILL.md)")
        linked = self.markdown("[runbook](references/one.md)\n")
        self.assertEqual(linked["score"], direct["score"])
        self.assertEqual(linked["documents_checked"], 3)
        self.assertEqual(json.loads(linked["signals"])["choice"], "references/two.md:2")
        unlinked = self.markdown("Use the documented rules.\n<!-- [hidden](references/one.md) -->")
        self.assertEqual(unlinked["B_guidance"], 0)
        self.assertEqual(unlinked["documents_checked"], 1)

    def test_unresolved_dependencies_and_scan_limits_are_visible(self):
        self.put("references/rules.md", "[bad](missing.md)\n`[sample](file.html)`\n")
        self.put("../outside.md", ZH)
        row = self.markdown("[outside](../outside.md)\n[doc](references/rules.md)\n")
        self.assertEqual(row["broken_refs"], 2)
        self.assertEqual(row["B_guidance"], 0)
        self.assertNotIn("dependencies", json.loads(row["signals"]))
        with patch.object(scorer.v2, "DOC_LIMIT", 1):
            row = self.markdown("[doc](references/rules.md)")
            self.assertEqual(row["skipped_documents"], "references/rules.md")
            self.assertEqual(row["E_integrity"], 0)

    def test_example_exception_cannot_hide_another_documents_dependency(self):
        self.put("references/example.md", "[demo](x.md)")
        self.put("references/real.md", "[required](x.md)")
        self.markdown("[sample](references/example.md) [recipe](references/real.md)")
        rule = ("sample", "references/example.md -> references/x.md", "illustration only")
        row = scorer.audit(self.package, allow=[rule])
        self.assertEqual(row["exempt_refs"], "references/example.md:1 -> references/x.md")
        self.assertEqual(row["unresolved_at"], "references/real.md:1 -> references/x.md")
        self.assertNotIn("dependencies", json.loads(row["signals"]))

    def test_lock_compatible_fingerprint_tracks_dependencies_and_ignores_eol(self):
        file = self.put("references/notes.md", "hello\n")
        first = scorer.audit(self.package)
        self.assertEqual(first["package_sha256"], skills_lock.tree_hash(self.package)[0])
        file.write_bytes(b"hello\r\n")
        self.put("__pycache__/example.pyc", "noise")
        self.assertEqual(first["package_sha256"], scorer.audit(self.package)["package_sha256"])
        file.write_bytes(b"changed\n")
        self.assertNotEqual(first["package_sha256"], scorer.audit(self.package)["package_sha256"])

    def test_inventory_excludes_examples_and_embedded_members_but_keeps_real_groups(self):
        for child in ("examples/demo", "skills/member"):
            self.put(child + "/SKILL.md", ZH)
        root = self.tmp / "SKILL"
        other = root / "dev/tier0/team/guides/skills/leaf"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_bytes(b"x")
        self.assertEqual(set(scorer.v2.discover(root)), {self.package, other})

    def test_explain_matches_actual_lines_and_report_not_old_statistics(self):
        out = self.tmp / "report"
        result = cli(AUDIT / "score_skills.py", "--root", self.package, "--self-check", "--check-padding",
                     "--out", out, "--date", "example", "--explain", "sample")
        self.assertEqual(result.returncode, 0, result.stderr)
        card = json.loads(result.stdout)
        self.assertEqual(card["signals"]["choice"], "SKILL.md:7")
        self.assertEqual(card["padding"], {"tested": 1, "v1_inflated": 1, "v2_changed": {}})
        self.assertEqual(card["task_state"], "unmeasured")
        self.assertEqual(sum(c["points"] for c in card["checks"]), card["score"])
        meta = json.loads((out / "example-capacity-meta.json").read_text(encoding="utf-8"))
        with (out / "example-capacity-scores.csv").open(encoding="utf-8-sig") as handle:
            report = "\n".join(render(meta, list(csv.DictReader(handle))))
        self.assertIn("SKILL.md:7", report)
        self.assertIn("Change one decisive fact", report)
        self.assertIn("Static coverage 10.0/10", report)
        self.assertEqual(report, (out / "example-capacity-audit.md").read_text(encoding="utf-8").strip())
        result = cli(AUDIT / "score_skills.py", "--root", self.package, "--explain", "other")
        self.assertEqual(result.returncode, 2)
        self.assertIn("no matching", result.stderr)

    def test_unbound_and_stale_records_both_preserve_history_without_bonuses(self):
        digest = scorer.audit(self.package)["package_sha256"]
        for binding, version in [("unversioned", None), ("stale", "a" * 64), ("current", digest)]:
            with self.subTest(binding=binding):
                record = dict(skill="sample", package_sha256=version)
                routing = dump(self.tmp / "routing.json", {"results": [dict(record, verdict="PASS")]})
                review = dump(self.tmp / "review.json", {"entries": [
                    dict(record, quality=8.5, reviewer="reader", date="2026-01-02",
                         note="replayed the counterexample", origin="review.md#choice", verdict="HIGH")]})
                result = cli(ROOT / "scripts/install_scores.py", "--json", "--root", self.tmp / "SKILL",
                             "--quality", review, "--behavioral", routing)
                self.assertEqual(result.returncode, 0, result.stderr)
                row = json.loads(result.stdout)
                self.assertEqual(row["routing_state"], binding)
                self.assertEqual(row["quality_state"], binding)
                self.assertEqual(row["select"] - row["capacity"], 1.5 if binding == "current" else 0)
                self.assertEqual(row["behavioral"], "PASS" if binding == "current" else "")
                card = {"skill": "sample", "package_sha256": digest}
                evidence.attach(card, evidence.load_records(routing, "results"), evidence.load_records(review, "entries"))
                self.assertEqual(card["quality_history"], "" if binding == "current" else 8.5)
                self.assertEqual(card["routing_history"], "" if binding == "current" else "PASS")

    def test_missing_measurement_is_distinct_from_measured_zero(self):
        card = {"skill": "sample", "package_sha256": "a" * 64}
        evidence.attach(card, {}, {})
        self.assertEqual((card["quality"], card["quality_state"]), ("", "unmeasured"))
        evidence.attach(card, {}, {"sample": {"package_sha256": "a" * 64, "quality": 0}})
        self.assertEqual((card["quality"], card["quality_state"]), (0, "current"))

    def test_malformed_or_ambiguous_ledger_fails(self):
        bad = [{"skill": "sample", "quality": q} for q in (True, float("nan"), 12, -1, "9")]
        bad.extend([{"skill": "sample", "quality": 9, "package_sha256": s} for s in ("bad", "c" * 64)])
        for row in bad:
            with self.subTest(row=row), self.assertRaises(ValueError):
                evidence.load_records(dump(self.tmp / "review.json", {"entries": [row]}), "entries")
        row = {"skill": "sample", "verdict": "PASS"}
        with self.assertRaisesRegex(ValueError, "contradicts"):
            evidence.routing_result(dict(row, verdicts=["WRONG"]))
        with self.assertRaisesRegex(ValueError, "duplicate skill"):
            evidence.load_records(dump(self.tmp / "routing.json", {"results": [row, row]}), "results")
        with self.assertRaises(ValueError):
            evidence.routing_result(dict(row, runs=2, verdicts=["PASS"]))

    def test_mixed_trials_keep_the_denominator_and_refuse_cross_version_merge(self):
        fail = dict(skill="sample", prompt="Try it", package_sha256="a" * 64, verdict="ABSTAIN")
        passed = dict(fail, verdict="PASS")
        combined = sweep.combine_trials("sample", [passed, fail])
        self.assertEqual(combined["verdict"], "MIXED")
        self.assertEqual(combined["verdicts"], ["PASS", "ABSTAIN"])
        history = dict(combined, verdict="PASS")  # old best-of-two summary
        self.assertEqual(evidence.routing_result(history)[0], "MIXED")
        self.assertEqual(sweep.combine_trials("sample", [history, passed])["runs"], 3)
        with self.assertRaisesRegex(ValueError, "different package"):
            sweep.combine_trials("sample", [fail, dict(passed, package_sha256=None)])

    def test_transcript_problems_and_user_echoes_cannot_earn_pass_or_abstain(self):
        case = dict(skill="sample", prompt="Evaluate")
        event = dict(type="tool_use", name="Skill", input={"skill": "sample"})
        chosen = json.dumps(dict(type="assistant", message={"content": [event]}))
        text = json.dumps(dict(type="assistant", message={"content": [dict(type="text", text="No")]}))
        for stream, code, expected in (
            (chosen, 0, "PASS"), (text, 0, "ABSTAIN"), (chosen, 1, "ERROR"),
            ("not json", 0, "ERROR"), (chosen.replace("assistant", "user"), 0, "ERROR"),
            (chosen + '\\n{"type":"result","is_error":true}', 0, "ERROR"),
        ):
            with self.subTest(expected=expected, code=code), patch.object(
                    sweep.subprocess, "run", return_value=subprocess.CompletedProcess([], code, stdout=stream)):
                self.assertEqual(sweep.run_case(case, 1)["verdict"], expected)

    def test_case_cannot_self_attest_or_survive_package_drift(self):
        case = {"skill": "sample", "prompt": "Try", "package_sha256": "d" * 64}
        with patch.object(sweep, "run_case", lambda c, _: dict(c, verdict="PASS")):
            self.assertNotIn("package_sha256", sweep.measured_case(case, 1, None))
            result = sweep.measured_case(case, 1, self.package.parent)
            self.assertEqual(result["package_sha256"], scorer.audit(self.package)["package_sha256"])

        def change(c, _):
            self.put("source.md", "Drift")
            return dict(c, verdict="PASS")

        with patch.object(sweep, "run_case", change):
            result = sweep.measured_case(case, 1, self.package.parent)
            self.assertEqual(result["verdict"], "ERROR")
            self.assertNotIn("package_sha256", result)

    def test_explicit_tests_report_pass_error_failure_and_empty_without_changing_static_score(self):
        for body, status in (("pass", "passed"), ("self.fail('no')", "failed"),
                             ("raise FileNotFoundError()", "error"), ("self.skipTest('missing')", "incomplete"),
                             ("", "incomplete")):
            with self.subTest(status=status, body=body):
                self.put("scripts/test_sample.py", ("import unittest\nclass Case(unittest.TestCase):\n"
                         f"    def test_case(self): {body}\n") if body else "# empty\n")
                result = cli(AUDIT / "score_skills.py", "--root", self.package, "--explain", "sample",
                             "--run-unittest", "scripts/test_sample.py")
                self.assertEqual(result.returncode, int(status != "passed"), result.stderr)
                card = json.loads(result.stdout)
                self.assertEqual(card["test_state"], status)
                self.assertEqual(card["score"], 10)
                self.assertEqual(card["task_state"], "unmeasured")

    def test_default_scan_does_not_execute_package_or_follow_external_test(self):
        marker = self.tmp / "marker"
        text = f"from pathlib import Path\nPath({str(marker)!r}).touch()\n"
        self.put("scripts/test_sample.py", text)
        self.put("../outside.py", text)
        result = cli(AUDIT / "score_skills.py", "--root", self.package, "--explain", "sample")
        self.assertEqual(json.loads(result.stdout)["test_state"], "unmeasured")
        with self.assertRaisesRegex(ValueError, "inside"):
            evidence.run_tests(self.package, "../outside.py", "a" * 64, scorer.v2.snapshot)
        self.assertFalse(marker.exists())

    def experiment(self, *, stage="heldout", policy="pass", integrity="pass", outcome="pass"):
        """Synthetic verifier fixture only. Two repeats remain one case."""
        folder = self.tmp / "trial"
        objects = folder / "objects"
        objects.mkdir(parents=True, exist_ok=True)
        fingerprint = scorer.audit(self.package)["package_sha256"]
        protocol = b"Verifier test, not real outcomes"
        (folder / "protocol.md").write_bytes(protocol)
        plan = dict(stage=stage, comparison="enablement", routing="forced", repeats=2,
                    environment_sha256="1" * 64, protocol_sha256=sha(protocol),
                    arms={"A": None, "B": fingerprint}, cases={"one": "2" * 64})
        plan_sha = sha(dump(folder / "plan.json", plan).read_bytes())
        trials, index = [], {}
        for repeat in (1, 2):
            for arm in ("A", "B"):
                key = f"{arm}{repeat}"
                result = dict(trial_id=key, case="one", arm=arm, repeat=repeat, block="pair",
                              case_sha256=plan["cases"]["one"], environment_sha256=plan["environment_sha256"],
                              loaded_skill=plan["arms"][arm], outcome="pass" if arm == "A" else outcome,
                              integrity=integrity, policy=policy, total_tokens=19, latency_ms=30, plan_sha256=plan_sha)
                proof = dict(result_sha256=canonical(result))
                for field in ("trace", "grader", "boundary", "policy"):
                    value = f"fixture {field} {key}".encode()
                    (objects / sha(value)).write_bytes(value)
                    proof[field + "_sha256"] = sha(value)
                index[key] = proof
                trials.append(json.dumps(dict(result, evidence_sha256=canonical(proof))))
        dump(folder / "evidence.json", index)
        (folder / "trials.jsonl").write_text("\n".join(trials), encoding="utf-8")
        return folder, fingerprint

    def test_pairing_reports_regressions_ties_and_independent_case_count(self):
        folder, digest = self.experiment(outcome="fail")
        status, result = evidence.paired(folder, digest)
        self.assertEqual(status, 0)
        self.assertEqual(result["case_counts"], {"wins": 0, "ties": 0, "losses": 1})
        self.assertEqual(result["B_minus_A"]["single_attempt_rate"], -1)
        self.assertEqual(result["proof_objects_verified"], 16)
        folder, digest = self.experiment(stage="pilot")
        card = cli(AUDIT / "score_skills.py", "--root", self.package, "--explain", "sample", "--trial-dir", folder)
        self.assertEqual(card.returncode, 0, card.stderr)
        row = json.loads(card.stdout)
        self.assertEqual(row["task_state"], "pilot/descriptive_only")
        self.assertEqual(row["experiment"]["case_counts"]["ties"], 1)
        self.assertEqual(row["score"], scorer.audit(self.package)["score"])

    def test_experiment_must_match_candidate_proof_bytes_and_complete_pairs(self):
        folder, digest = self.experiment()
        with self.assertRaisesRegex(ValueError, "arm B"):
            evidence.paired(folder, "3" * 64)
        obj = next((folder / "objects").iterdir())
        old = obj.read_bytes()
        obj.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "proof object fingerprint"):
            evidence.paired(folder, digest)
        obj.write_bytes(old)
        trials = folder / "trials.jsonl"
        trials.write_text("\n".join(trials.read_text(encoding="utf-8").splitlines()[:-1]), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "missing arm"):
            evidence.paired(folder, digest)

    def test_blocked_trials_never_supply_a_gain(self):
        for key, code in (("policy", 4), ("integrity", 3)):
            with self.subTest(key=key):
                folder, digest = self.experiment(**{key: "fail"})
                status, result = evidence.paired(folder, digest)
                self.assertEqual(status, code)
                self.assertNotIn("B_minus_A", result)
                self.assertNotIn("case_counts", result)


if __name__ == "__main__":
    unittest.main()
