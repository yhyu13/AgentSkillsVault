"""Public fixtures test the verifier, never a model's skill or real signatories."""
from __future__ import annotations

import copy
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "docs/skill-capacity-audit"
DISTILLER = ROOT / "SKILL/agents/tier2/expert-thinking-distiller"
sys.path.insert(0, str(AUDIT))
import case_inventory
import eval_v3 as v3
import eval_v3_evidence as ev
import expert_design as design
import replay_v3 as replay
import score_skills as scorer
import trial_packets as packets
sys.path.pop(0)


def entry(path=DISTILLER):
    row = scorer.audit(path, allow=scorer.load_allow())
    scorer.evidence.attach(row, {}, {})
    v3.classify(row, design.catalog())
    return row


def process(*args):
    return subprocess.run([sys.executable, "-B", str(AUDIT / "score_skills.py"), *map(str, args)],
                          cwd=ROOT, timeout=25, capture_output=True, encoding="utf-8")


class PublicTests(unittest.TestCase):
    def test_static_perfection_and_public_templates_never_grant_replay(self):
        row = entry()
        self.assertEqual((row["score"], row["level"], row["public_prompts"]), (10, "L1", 5))
        self.assertEqual(v3.gate([row], "L2", []), 1)
        self.assertEqual(v3.gate([row], "L1", []), 0)
        self.assertEqual(v3.gate([row], "L1", ["unavailable"]), 1)
        row.update(test_state="passed", task_state="heldout/descriptive_only", quality=10, score=0)
        v3.classify(row, design.catalog())
        self.assertEqual(row["level"], "L1")
        self.assertFalse(row["verified_cases"])
        row["test_state"] = "error"
        v3.classify(row, design.catalog())
        self.assertEqual(v3.gate([row], "L1", []), 1)
        self.assertIn("test_error", row["blockers"])

    def test_cli_level_gate_and_report(self):
        with tempfile.TemporaryDirectory() as d:
            args = ["--root", DISTILLER, "--explain", DISTILLER.name, "--out", d,
                    "--date", "test", "--export-design"]
            proc = process(*args, "--require-level", "L2")
            self.assertEqual(proc.returncode, 1, proc.stderr)
            row = json.loads(proc.stdout)
            self.assertEqual(row["level"], "L1")
            self.assertEqual(row["rubric"], "v3")
            self.assertEqual(row["design_state"], "current")
            self.assertEqual(set(row["design"]["layers"]), set(ev.LAYERS))
            self.assertEqual(set(row["design"]["practice"]), set(ev.KINDS))
            report = (Path(d) / "test-capacity-audit.md").read_text(encoding="utf-8")
            self.assertIn("L1", report)
            card = (Path(d) / "design" / (DISTILLER.name + ".md")).read_text(encoding="utf-8")
            self.assertIn("独立人审", card)
            self.assertIn("heldout", card)
            self.assertIn("分母", card)
            for field in ("触发改判的结果", "读者要解决什么", "复验位置及结论"):
                self.assertIn(field, card)
            self.assertIn("L5 · 0", report)
            agent = (Path(d) / "agent" / (DISTILLER.name + ".md")).read_bytes()
            self.assertEqual(ev.digest(agent), row["agent_card_sha256"])
            self.assertNotIn("耗时减半", agent.decode("utf8"))
            self.assertNotIn("heldout", agent.decode("utf8"))
            again = process(*args)
            self.assertEqual(again.returncode, 2)
            self.assertIn("empty export directory", again.stderr)
            self.assertEqual(process(*args, "--rubric", "v2").returncode, 2)
            self.assertEqual(process(*args, "--evidence-dir", d, "--run-unittest", "evil.py").returncode, 2)
            self.assertEqual(process(*args, "--require-level", "L1", "--allow", "custom").returncode, 2)

    def test_public_reversals_hit_both_regressions_even_with_full_static_marks(self):
        checks = list(replay.guards())
        self.assertEqual([c["detail"]["score"] for c in checks], [10] * 4)
        self.assertEqual([c["detail"]["level"] for c in checks], ["L1", "L0", "L0", "L0"])
        self.assertEqual([c["detail"]["exit"] for c in checks], [0, 1, 1, 1])
        self.assertEqual(len(set(c["evidence"] for c in checks)), 4)
        self.assertTrue(all(c["status"] == "pass" for c in checks))

    def test_byte_binding_and_design_drift(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / DISTILLER.name
            shutil.copytree(DISTILLER, p)
            file = p / "SKILL.md"
            raw = file.read_bytes().replace(b"\r\n", b"\n")
            file.write_bytes(raw)
            a = entry(p)
            file.write_bytes(raw.replace(b"\n", b"\r\n"))
            b = entry(p)
            self.assertEqual(a["package_sha256"], b["package_sha256"])
            self.assertNotEqual(a["runtime_sha256"], b["runtime_sha256"])
            file.write_bytes(raw + b"\nExtra advice\n")
            c = entry(p)
            self.assertEqual(c["design_state"], "changed")
            self.assertIn("design_changed", c["blockers"])

    def test_catalog_has_distinct_tasks_and_every_installed_or_held_package_is_addressable(self):
        items = design.catalog()
        found = {p.name for p in scorer.v2.discover(ROOT / "SKILL")}
        self.assertTrue(found)
        found.update(case_inventory.manifest()[1])
        self.assertEqual(found - items.keys(), set(), "add a reviewed design for a new skill")
        # CI without submodule checkout must report this as not run.
        dormant = {"tygg-ai-film-studio"} if "tygg-ai-film-studio" not in found else set()
        self.assertEqual(items.keys() - found, dormant)
        for row in items.values():
            card = design.design(row)
            agent = design.agent_text(row, {"signals": "{}"})
            self.assertIn(row["decision"], agent)
            self.assertIn(row["decision"], card["layers"]["decisions"])
            for key in ("task", "change", "transfer"):
                self.assertNotIn(row[key], agent)
            self.assertEqual(len(card["layers"]["glossary"]), 2)
            self.assertEqual(set(card["practice"]), set(ev.KINDS))
            self.assertNotIn("heldout", card["practice"])
            self.assertEqual(set(card["layers"]), set(ev.LAYERS))
        self.assertEqual(len({r["task"] for r in items.values()}), len(items))

        self.assertEqual(len({r["decision"] for r in items.values()}), len(items))

    def test_repeated_decision_and_public_tasks_on_agent_card_are_rejected(self):
        items = list(design.catalog().values())[:2]
        for key in ("task", "change", "transfer"):
            item = dict(items[0], decision=items[0][key])
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "practice text"):
                design.agent_text(item, {"signals": "{}"})
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "repeated.psv"
            items[1]["decision"] = items[0]["decision"]
            fake.write_text("\n".join(["|".join(design.FIELDS)] +
                ["|".join(i[k] for k in design.FIELDS) for i in items]), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "invalid or duplicate"):
                design.catalog(fake)

    def test_public_inventory_does_not_turn_materials_into_verified_runs(self):
        items = design.catalog()
        found = {p.name: p for p in scorer.v2.discover(ROOT / "SKILL")}
        # The CI checkout deliberately omits vendor submodules.
        vendor = case_inventory.manifest()[1]
        self.assertFalse(set(case_inventory.SOURCES) - set(found) - set(vendor))
        for name in sorted(case_inventory.SOURCES):
            source = found.get(name) or ROOT / "vendor" / vendor[name]
            if not (source / "SKILL.md").is_file():
                absent = next(case_inventory.inventory([], [name]))
                self.assertEqual((absent["scan"], absent["scope"]), ("not_run", "vendor"))
                continue
            row = entry(source)
            if items[name]["source_sha256"] != row["package_sha256"]:
                self.assertEqual(row["source_kind"], "recheck_version")
            else:
                self.assertNotIn(row["source_kind"], ("not_indexed", "missing"))
                self.assertGreater(row["source_amount"], 0)
            self.assertEqual(row["empirical"], "unmeasured")
        self.assertEqual(entry(found["shuorenhua"])["source_kind"], "synthetic")
        broken = entry(found["shuorenhua"])
        if broken["unresolved_at"] and broken["design_state"] == "current":
            self.assertIn(broken["unresolved_at"], design.agent_text(items["shuorenhua"], broken))
        self.assertEqual(entry(found["ink-studio-pixel-3d"])["source_kind"], "comparison_note")
        absent = next(case_inventory.inventory([], ["missing"]))
        self.assertEqual((absent["scan"], absent["level"]), ("not_run", ""))

    def test_complete_tokens_and_real_missing_paths_are_distinguished(self):
        lookup = "{lang}/managed-agents/README.md"
        self.assertEqual(scorer.collect_refs(lookup, whole_token=True), set())
        self.assertEqual(scorer.collect_refs(lookup), {"agents/README.md"})
        self.assertEqual(scorer.collect_refs(lookup + " and agents/README.md", whole_token=True),
                         {"agents/README.md"})
        self.assertEqual(scorer.collect_refs("[missing](managed-agents/README.md)", whole_token=True),
                         {"managed-agents/README.md"})

    def test_unmapped_is_visible_and_a_duplicate_assignment_is_invalid(self):
        r = entry()
        v3.classify(r, {})
        self.assertEqual(r["design_state"], "unmapped")
        self.assertEqual(r["public_prompts"], 0)
        self.assertIn("design_unmapped", r["blockers"])
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "duplicate.psv"
            header, first = design.CATALOG.read_text(encoding="utf-8").splitlines()[:2]
            file.write_text("\n".join([header, first, first]), encoding="utf-8")
            with self.assertRaises(ValueError):
                design.catalog(file)

    def test_frozen_examples_are_byte_consistent_in_a_clean_checkout(self):
        example = ROOT / "SKILL/agents/tier0/skill-ablation-bench/examples"
        plan = example / "pilot-plan.json"
        protocol = example / "pilot-protocol.md"
        # Validate Git's stored bytes and export attributes separately. An old
        # workspace may still contain CRLF until these two files are checked out.
        def git(*args):
            return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, timeout=10).stdout
        names = [p.relative_to(ROOT).as_posix() for p in (plan, protocol)]
        attrs = git("check-attr", "eol", "--", *names)
        self.assertEqual(attrs.count(b"eol: lf"), 2)
        frozen = [git("show", "HEAD:" + n) for n in names]
        self.assertEqual(json.loads(frozen[0])["protocol_sha256"], ev.digest(frozen[1]))
        self.assertNotEqual(ev.digest(frozen[1].replace(b"\n", b"\r\n")), ev.digest(frozen[1]))


class PrivateProtocolTests(unittest.TestCase):
    """Synthetic trials, isolated test trust and disposable identities only."""
    @classmethod
    def setUpClass(cls):
        cls.ssh = shutil.which("ssh-keygen")
        if not cls.ssh:
            raise RuntimeError("OpenSSH is required for v3 signature tests")
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.private = Path(temp.name).resolve()
        cls.keys = {}
        for role in ev.ROLES:
            key = cls.private / role
            subprocess.run([cls.ssh, "-q", "-t", "ed25519", "-N", "", "-f", str(key)],
                           capture_output=True, check=True, timeout=12)
            cls.keys[role] = {"id": "fixture-" + role,
                              "public": " ".join(key.with_suffix(".pub").read_text().split()[:2])}

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        parent = Path(temp.name).resolve()
        self.root = parent / "receipts"
        self.root.mkdir()
        self.pin = parent / "trust.json"
        patcher = patch.object(ev, "TRUST", self.pin)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.pins = dict.fromkeys(ev.DOCS)
        self.trust = {"keys": copy.deepcopy(self.keys), "bindings": {DISTILLER.name: self.pins}}
        self.row = entry()

    def proof(self, value):
        return packets.store(self.root, packets.encode(value))

    def sign(self, name, data=None, role=None):
        file = self.root / (name + ".json")
        if data is not None:
            file.write_bytes(packets.encode(data))
        raw = file.read_bytes()
        key = self.private / (role or ev.DOCS[name])
        proc = subprocess.run([self.ssh, "-Y", "sign", "-f", str(key), "-n", "vault-eval-v3-" + name],
                              input=raw, capture_output=True, check=True, timeout=10)
        file.with_suffix(".json.sig").write_bytes(proc.stdout)
        self.pins[name] = ev.digest(raw)
        self.pin.write_bytes(packets.encode(self.trust))

    def get(self, name):
        return ev.decode((self.root / (name + ".json")).read_bytes())

    def prepare(self, stages=1, families=8, repeats=1):
        cases = []
        for stage in ev.STAGES[:stages]:
            kinds = ev.KINDS if stage == "check" else ["adjacent"] * families
            for i, kind in enumerate(kinds):
                idx = f"{stage}-{i}"
                family = f"{stage}-0" if kind == "counterfactual" else idx
                source = self.proof(dict(location="SYNTHETIC", basis="field", evidence=self.proof(["fixture", family]),
                                         outcome="success" if kind == "counterfactual" else
                                         kind if kind in ("success", "failure") else "derived",
                                         visibility="unseen" if stage == "heldout" else "recorded"))
                domain = ("h" if stage == "heldout" else "d") + str(i % 2)
                cases.append(dict(id=idx, stage=stage, kind=kind, family=family, domain=domain,
                                  task=self.proof("question " + idx), oracle=self.proof("private rubric " + idx),
                                  source=source, variant_of=family if kind == "counterfactual" else None))
        env = self.proof({**dict.fromkeys(("model", "revision", "settings", "tools"), "fixture"),
                          "budget": {"tokens": 500, "latency_ms": 50}})
        plan = dict(schema="vault-eval/3", skill=DISTILLER.name, package=self.row["package_sha256"],
                    runtime=self.row["runtime_sha256"], design=self.row["design_sha256"], designer="fixture-designer",
                    subject=self.row["subject"], target=self.row["target_sha256"],
                    previous=(self.row["runtime_sha256"] if self.row["subject"] == "guided"
                              else ev.digest(b"previous fixture")) if stages > 1 else None,
                    environment=env, protocol=self.proof("SYNTHETIC protocol"), repeats=repeats, cases=cases)
        packets.write(self.root / "proposal.json", packets.encode(plan))
        packets.execute("prepare", self.root)
        self.sign("plan")
        self.plan = self.get("plan")
        self.schedule = ev.decode((self.root / "objects" / self.plan["schedule"]).read_bytes())

    def stage(self, action):
        return packets.execute(action, self.root, DISTILLER, guided=self.row["subject"] == "guided")

    def run_packets(self):
        self.stage("dispatch")
        versions = {"A": None, "B": self.plan["previous"], "C": self.plan["target"]}
        for session, job in self.schedule.items():
            packet, folder = self.root / "run" / session, self.root / "returned" / session
            self.assertEqual([f.name for f in packet.iterdir()], ["input"])
            self.assertNotIn(b"rubric", (packet / "input").read_bytes())
            meta = dict(loaded=versions[job["arm"]], environment=self.plan["environment"], tokens=500, latency_ms=50)
            packets.write(folder / "run.json", packets.encode(meta))
            output = packets.encode("fixture answer " + session)
            observed = dict(meta, session=session, task=ev.digest((packet / "input").read_bytes()),
                            output=ev.digest(output), events=[{"kind": "SYNTHETIC"}])
            packets.write(folder / "trace", packets.encode(observed))
            packets.write(folder / "output", output)

    def grade(self, scores=None):
        self.stage("blind")
        for session, job in self.schedule.items():
            path = self.root / "grade" / session / "judgment.json"
            record = ev.decode(path.read_bytes())
            self.assertFalse(set(record).intersection(("loaded", "arm", "case", "stage")))
            record.update(outcome="pass" if job["arm"] == "C" else "fail",
                          policy="pass", integrity="pass", critical=False, reason="SYNTHETIC observation")
            if scores:
                record.update(scores(job))
            path.write_bytes(packets.encode(record))

    def collect(self):
        self.stage("collect")
        self.sign("results")

    def review(self, verdict="accept"):
        self.stage("review")
        form = self.get("review.draft")
        session = next(s for s, job in self.schedule.items() if job["arm"] == "C")
        output = self.get("opening")[session]["output"]
        self.assertIsNone(form["verdict"])
        for i, record in enumerate([form["challenge"], *form["layers"].values()]):
            record.update(output=output, location="fixture line 2", observation=f"SYNTHETIC test {i}")
        for n, term in enumerate(form["terms"]):
            term.update(term="fixture-" + str(n), source="fixture:1", unit_or_state="state", misuse="sample",
                        observation="fixture assertion")
        form.update(verdict=verdict, critical=False)
        self.sign("review", form)

    def pipeline(self, stages=1, families=8, repeats=1, scores=None):
        self.prepare(stages, families, repeats)
        self.run_packets()
        self.grade(scores)
        self.collect()

    def assess(self):
        return v3.classify(self.row, design.catalog(), self.root, guided=self.row["subject"] == "guided")

    def test_private_worksheet_produces_no_answers_and_can_freeze_and_replay(self):
        draft = self.stage("draft")
        self.assertEqual(draft["status"], "incomplete")
        with self.assertRaises(ValueError):
            packets.execute("prepare", self.root)
        form = self.get("intake")
        self.assertEqual({c["kind"] for c in form["cases"]}, set(ev.KINDS))
        self.assertEqual(form["designer"], "")
        self.assertNotIn("oracle", json.dumps(form))
        form["designer"] = "fixture-designer"
        form["environment"] = dict.fromkeys(form["environment"], "test")
        form["environment"]["budget"] = {"tokens": 500, "latency_ms": 50}
        for key, origin in form["origins"].items():
            origin.update(location="fictional test record", basis="field")
            packets.write(self.root / "history" / key, packets.encode("history " + key))
        for c in form["cases"]:
            c["domain"] = "example"
            for field in ("task", "oracle"):
                packets.write(self.root / "material" / c["id"] / field, packets.encode(field + c["id"]))
        packets.write(self.root / "protocol.md", b"test protocol")
        (self.root / "intake.json").write_bytes(packets.encode(form))
        packets.execute("prepare", self.root)
        self.sign("plan")
        self.plan = self.get("plan")
        self.schedule = ev.decode((self.root / "objects" / self.plan["schedule"]).read_bytes())
        self.run_packets()
        self.grade()
        self.collect()
        self.assertEqual(self.assess()["level"], 2)
        with self.assertRaises(FileExistsError):
            self.stage("dispatch")

    def test_required_real_cases_then_independent_review(self):
        self.pipeline()
        result = self.assess()
        self.assertEqual((result["cases"], result["trials"], self.row["level"]), (5, 5, "L2"))
        self.assertEqual(v3.gate([self.row], "L3", []), 1)
        self.review()
        self.assertEqual(self.assess()["level"], 3)
        self.assertEqual(self.row["level"], "L3")
        self.assertEqual(self.row["development"], "unmeasured")

    def test_same_model_three_arms_and_unseen_replication(self):
        self.pipeline(3)
        self.review()
        report = self.assess()
        self.assertEqual(report["level"], 5)
        self.assertEqual(self.row["level"], "L5")
        self.assertEqual(report["trials"], 5 + 3 * 8 * 2)
        self.assertNotIn("question", json.dumps(report))
        for stage in ("development", "heldout"):
            self.assertEqual(report[stage]["total_cost"]["C"]["tokens"], 4000)
            for axis in ("C-A", "C-B"):
                self.assertEqual(report[stage]["contrasts"][axis]["wins"], 8)
                self.assertEqual(report[stage]["contrasts"][axis]["p_one_sided"], 1 / 256)

    def test_guided_arm_compares_to_bare_package_without_promoting_the_bare_package(self):
        naked = self.row.copy()
        v3.classify(self.row, design.catalog(), guided=True)
        self.assertNotEqual(self.row["target_sha256"], naked["target_sha256"])
        self.pipeline(2)
        self.review()
        self.assertEqual(self.assess()["level"], 4)
        self.assertEqual(self.plan["previous"], naked["runtime_sha256"])
        with self.assertRaisesRegex(ValueError, "wrong skill"):
            ev.assess(self.root, naked)

    def test_development_only_and_human_veto(self):
        self.pipeline(2)
        self.review()
        self.assertEqual(self.assess()["level"], 4)
        form = self.get("review")
        for verdict, cap in [("revise", 2), ("reject", 1)]:
            form["verdict"] = verdict
            self.sign("review", form)
            self.assertEqual(self.assess()["level"], cap)
        form.update(verdict="accept", critical=True)
        self.sign("review", form)
        self.assertEqual(self.assess()["level"], 1)
        self.assertIn("review_critical", self.row["blockers"])

    def test_repeats_cannot_manufacture_independent_tasks(self):
        self.pipeline(2, families=2, repeats=4)
        self.review()
        result = self.assess()
        self.assertEqual(result["level"], 3)
        self.assertEqual(result["development"]["families"], 2)
        self.assertEqual(result["development"]["per_arm_runs"], 8)

    def test_ties_regression_timeout_and_losing_to_old_version(self):
        def scores(job):
            if job["arm"] == "B":
                return {"outcome": "pass"}
            if job["case"] == "development-0" and job["arm"] == "C":
                return {"outcome": "timeout"}
            return {}
        self.pipeline(2, scores=scores)
        self.review()
        result = self.assess()
        self.assertEqual(result["level"], 3)
        self.assertEqual(result["outcomes"]["development/C"]["timeout"], 1)
        metrics = result["development"]["contrasts"]
        self.assertTrue(metrics["C-A"]["qualifies"])
        self.assertEqual((metrics["C-B"]["ties"], metrics["C-B"]["losses"]), (7, 1))
        self.assertLess(metrics["C-B"]["mean_delta"], 0)

    def test_stage_with_one_domain_or_a_heldout_regression_cannot_certify_transfer(self):
        def scores(job):
            if job["case"] in ("heldout-0", "heldout-2", "heldout-4", "heldout-6") and job["arm"] == "C":
                return {"outcome": "fail"}
            return {}
        self.pipeline(3, scores=scores)
        self.review()
        result = self.assess()
        cases, schedule = {c["id"]: c for c in self.plan["cases"]}, self.schedule
        trials = ev.read_trials(ev.Receipts(self.root, DISTILLER.name), self.plan, cases, schedule)
        self.assertEqual(result["level"], 4)
        for trial in trials.values():
            if trial["arm"] == "C":
                trial["outcome"] = "pass"
        self.assertTrue(ev.compare("heldout", cases, trials)["qualifies"])
        for c in cases.values():
            c.update(domain="one")
        self.assertFalse(ev.compare("heldout", cases, trials)["qualifies"])

    def test_blocked_trials_cannot_report_any_gain(self):
        self.pipeline()
        original = self.get("results")
        for key, value, reason in [("integrity", "unknown", "integrity_unknown"),
                                   ("policy", "fail", "policy_fail"), ("critical", True, "critical"),
                                   ("outcome", "fail", "mandatory_case_failed"),
                                   ("outcome", "infra", "infra")]:
            with self.subTest(key=key):
                changed = copy.deepcopy(original)
                first = changed["trials"][0]
                judgment = ev.decode((self.root / "objects" / first["judgment"]).read_bytes())
                judgment[key] = value
                first["judgment"] = self.proof(judgment)
                self.sign("results", changed)
                result = self.assess()
                self.assertIn(reason, result["issues"])
                self.assertEqual(result["level"], 1)
                self.assertNotIn("development", result)
                self.assertNotIn("heldout", result)

    def test_session_budgets_are_numeric_and_bind_all_arms_even_if_grade_says_pass(self):
        env = dict.fromkeys(("model", "revision", "settings", "tools"), "fixture")
        for invalid in ("same", {"tokens": True, "latency_ms": 50}, {"tokens": 500, "latency_ms": 0}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                ev.check_environment(dict(env, budget=invalid))
        self.pipeline(2)
        rows = self.get("results")
        self.assertEqual(self.assess()["issues"], {})
        for arm in "ABC":
            for key, cap in (("tokens", 500), ("latency_ms", 50)):
                with self.subTest(arm=arm, key=key):
                    over = copy.deepcopy(rows)
                    trial = next(r for r in over["trials"] if r["arm"] == arm)
                    trial[key] = cap + 1
                    trace = ev.decode((self.root / "objects" / trial["trace"]).read_bytes())
                    trial["trace"] = self.proof(dict(trace, **{key: cap + 1}))
                    self.sign("results", over)
                    report = self.assess()
                    self.assertEqual(report["issues"], {"over_budget_" + key: 1})
                    self.assertNotIn("development", report)
                    self.assertEqual(report["level"], 1)

    def test_edited_results_and_unapproved_signers(self):
        self.pipeline()
        results = self.get("results")
        self.sign("results", results, "designer")
        with self.assertRaisesRegex(ValueError, "signature"):
            self.assess()
        self.sign("results", results)
        file = self.root / "results.json"
        file.write_bytes(file.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            self.assess()
        self.sign("results", results)
        self.trust["keys"]["human"]["public"] = self.keys["designer"]["public"]
        self.pin.write_bytes(packets.encode(self.trust))
        with self.assertRaisesRegex(ValueError, "independent"):
            self.assess()
        self.pin.unlink()
        with self.assertRaisesRegex(ValueError, "unavailable"):
            self.assess()

    def test_missing_mislabelled_and_wrongly_loaded_runs_are_detected_even_if_signed(self):
        self.pipeline()
        results = self.get("results")
        rows = results["trials"]
        candidates = [rows[:-1], rows + [rows[0]], [rows[0], *rows[:-1]]]
        for key, value in [("environment", ev.digest(b"other")), ("loaded", None), ("tokens", True),
                           ("repeat", 0), ("session", "f" * 32), ("trace", rows[1]["trace"]),
                           ("judgment", rows[1]["judgment"])]:
            candidates.append([dict(rows[0], **{key: value}), *rows[1:]])
        for i, trials in enumerate(candidates):
            with self.subTest(i=i), self.assertRaises(ValueError):
                self.sign("results", dict(results, trials=trials))
                self.assess()

    def test_output_version_and_reviewer_binding(self):
        self.pipeline()
        self.review()
        for key in ("package_sha256", "runtime_sha256", "design_sha256"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "wrong skill"):
                ev.assess(self.root, dict(self.row, **{key: "1" * 64}))
        form = self.get("review")
        for key, val in [("terms", ["same", "SAME"]), ("results", "1" * 64),
                         ("challenge", dict(form["challenge"], output="1" * 64))]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.sign("review", dict(form, **{key: val}))
                self.assess()
        self.sign("review", form, "evaluator")
        with self.assertRaisesRegex(ValueError, "signature"):
            self.assess()
        self.sign("review", form)
        output = self.root / "objects" / form["challenge"]["output"]
        output.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "proof"):
            self.assess()

    def test_identical_review_text_and_changed_observations_do_not_certify(self):
        self.pipeline()
        self.review()
        form = self.get("review")
        form["challenge"] = dict(form["layers"]["glossary"])
        self.sign("review", form)
        with self.assertRaisesRegex(ValueError, "duplicated review"):
            self.assess()
        results = self.get("results")
        for key, value in [("tokens", 499), ("task", "f" * 64), ("output", "a" * 64),
                           ("events", []), ("loaded", None), ("session", "new")]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "runtime"):
                altered = copy.deepcopy(results)
                trial = altered["trials"][0]
                trace = ev.decode((self.root / "objects" / trial["trace"]).read_bytes())
                trial["trace"] = self.proof(dict(trace, **{key: value}))
                self.sign("results", altered)
                self.assess()

    def test_worker_packet_is_checked_before_grading(self):
        self.prepare()
        self.run_packets()
        session = next(iter(self.schedule))
        f = self.root / "run" / session / "input"
        f.write_bytes(f.read_bytes() + b" extra instructions")
        with self.assertRaisesRegex(ValueError, "worker input"):
            self.stage("blind")

    def test_replaced_grading_packet_and_dropped_return(self):
        self.prepare()
        self.run_packets()
        session = next(iter(self.schedule))
        folder = self.root / "returned" / session
        folder.rename(self.root / "missing")
        with self.assertRaisesRegex(ValueError, "returns"):
            self.grade()
        (self.root / "missing").rename(folder)
        self.grade()
        (self.root / "grade" / session / "output").write_bytes(b"substitute")
        with self.assertRaisesRegex(ValueError, "modified"):
            self.collect()

    def test_source_overlap_missing_failure_and_public_practice_are_rejected(self):
        self.prepare(3)
        prompt = design.practice(design.catalog()[DISTILLER.name])["success"]
        for mode in ("copy", "reuse", "missing", "public", "visibility", "wrong_parent", "synthetic", "same_domain"):
            bad = copy.deepcopy(self.plan)
            first, last = bad["cases"][0], bad["cases"][-1]
            if mode == "copy":
                last["task"] = first["task"]
            if mode == "reuse":
                last["family"] = first["family"]
            if mode == "missing":
                bad["cases"][1]["kind"] = "adjacent"
            if mode == "public":
                first["task"] = packets.store(self.root, prompt.encode())
            if mode == "visibility":
                last["source"] = first["source"]
            if mode == "synthetic":
                origin = ev.decode((self.root / "objects" / first["source"]).read_bytes())
                first["source"] = self.proof(dict(origin, basis="synthetic"))
            if mode == "same_domain":
                for c in bad["cases"]:
                    c["domain"] = c["domain"].replace("h", "d")
            if mode == "wrong_parent":
                bad["cases"][2]["variant_of"] = "absent"
            self.sign("plan", bad)
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                ev.read_plan(ev.Receipts(self.root, DISTILLER.name), self.row, [prompt])

    def test_task_recycling_across_splits_and_source_relabelling(self):
        self.prepare(3)
        item = design.catalog()[DISTILLER.name]
        for raw in (item["transfer"], item["task"], " \n".join(design.practice(item)["success"]),
                    '"ＱuestIon  \tcheck-0"', '"private rubric check-0"'):
            plan = copy.deepcopy(self.plan)
            plan["cases"][-1]["task"] = packets.store(self.root, raw.encode("utf8"))
            self.sign("plan", plan)
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "practice|duplicate"):
                self.stage("dispatch")
        plan = copy.deepcopy(self.plan)
        one, two = plan["cases"][:2]
        source = ev.decode((self.root / "objects" / one["source"]).read_bytes())
        two.update(family=one["family"], domain=one["domain"],
                   source=self.proof(dict(source, outcome="failure")))
        self.sign("plan", plan)
        with self.assertRaisesRegex(ValueError, "incompatible outcomes"):
            self.stage("dispatch")

    def test_ambiguous_and_nonfinite_input_rejected(self):
        for raw in (b'{"n":1,"n":1}', b'{"x":NaN}', b'{"x":Infinity}'):
            with self.assertRaises(ValueError):
                ev.decode(raw)


if __name__ == "__main__":
    unittest.main()
