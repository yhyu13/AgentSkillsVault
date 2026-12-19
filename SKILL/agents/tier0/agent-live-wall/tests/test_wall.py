"""Unit and integration tests for agent-live-wall (stdlib only)."""
from __future__ import annotations

import base64
import contextlib
import http.client
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import wall_core as core  # noqa: E402
import wall_digest  # noqa: E402
import wall_publish  # noqa: E402
import wall_server  # noqa: E402

TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)
TINY_GIF = b"GIF89a" + b"\x00" * 20
TINY_JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 20


def make_agent(**overrides):
    record = {
        "id": "astra-ui",
        "name": "Astra UI",
        "status": "working",
        "activity": "Building the live wall page.",
        "model": "gpt-6.3-astra",
        "role": "UI helper",
        "job": "live-wall-page",
        "updated_at": "2026-12-17T03:40:00Z",
        "jobs_started": 2,
        "jobs_finished": 1,
        "image": None,
    }
    record.update(overrides)
    return record


class CoreTest(unittest.TestCase):
    def test_valid_ids(self):
        for value in ("a", "astra-ui", "agent_01", "x" * 48):
            self.assertEqual(core.validate_agent_id(value), value)

    def test_invalid_ids(self):
        for value in ("", "Astra", "a/b", "a.b", "-a", "a" * 49, "astra ui", "中文", None, 12):
            with self.assertRaises(ValueError):
                core.validate_agent_id(value)

    def test_redact_openai_key(self):
        text, n = core.redact_text("use sk-proj-abcdefghijklmnopqrstuvwxyz now")
        self.assertEqual(n, 1)
        self.assertNotIn("abcdefghijklmnop", text)
        self.assertIn("[REDACTED_KEY]", text)

    def test_redact_anthropic_key(self):
        text, n = core.redact_text("key sk-ant-api03-ABCDEFGHIJKLMNOPQRSTUV")
        self.assertEqual(n, 1)
        self.assertNotIn("ABCDEFGHIJKLMNOP", text)

    def test_redact_github_tokens(self):
        text, n = core.redact_text("ghp_abcdefghijklmnopqrstuvwxyz0123456789 and github_pat_11ABCDEFGHIJKLMNOPQRSTUV")
        self.assertEqual(n, 2)
        self.assertNotIn("ghp_", text)
        self.assertNotIn("github_pat_", text)

    def test_redact_aws_key(self):
        text, n = core.redact_text("AKIAABCDEFGHIJKLMNOP")
        self.assertEqual(n, 1)
        self.assertNotIn("AKIA", text)

    def test_redact_slack_token(self):
        text, n = core.redact_text("xoxb-1234567890-abcdefghij")
        self.assertEqual(n, 1)
        self.assertIn("[REDACTED_TOKEN]", text)

    def test_redact_bearer(self):
        for token in ("abcdefghijklmnopqrstuvwxyz012345", "abc"):
            text, n = core.redact_text("Authorization: Bearer " + token)
            self.assertEqual(n, 1)
            self.assertIn("[REDACTED_BEARER]", text)
            self.assertNotIn(token, text)

    def test_redact_assignment(self):
        text, n = core.redact_text("api_key=supersecret123 password: hunter2secret")
        self.assertEqual(n, 2)
        self.assertNotIn("supersecret123", text)
        self.assertNotIn("hunter2secret", text)
        self.assertIn("api_key=[REDACTED]", text)

    def test_redact_private_key_block(self):
        block = "-----BEGIN RSA PRIVATE KEY-----\nAAAA\nBBBB\n-----END RSA PRIVATE KEY-----"
        text, n = core.redact_text("before " + block + " after")
        self.assertEqual(n, 1)
        self.assertNotIn("AAAA", text)
        self.assertIn("[REDACTED_PRIVATE_KEY]", text)

    def test_redact_preserves_plain_text(self):
        text, n = core.redact_text("Rendered 12 guards in Blender; commit 04977e15f3dfd6ee4b74c887dac3eb52665d6c92")
        self.assertEqual(n, 0)
        self.assertIn("04977e15f3dfd6ee4b74c887dac3eb52665d6c92", text)

    def test_parse_ts_variants(self):
        self.assertAlmostEqual(core.parse_ts("2026-12-17T03:40:00Z"), 1797478800.0, places=0)
        self.assertIsNotNone(core.parse_ts("2026-12-17T11:40:00+08:00"))
        self.assertIsNotNone(core.parse_ts("2026-12-17T03:40:00"))
        self.assertIsNone(core.parse_ts("not a date"))
        self.assertIsNone(core.parse_ts(None))
        self.assertIsNone(core.parse_ts(12345))

    def test_normalize_full_record(self):
        clean, warnings = core.normalize_agent(make_agent(), expected_id="astra-ui")
        self.assertEqual(warnings, [])
        self.assertEqual(clean["id"], "astra-ui")
        self.assertEqual(clean["status"], "working")
        self.assertEqual(clean["jobs_started"], 2)
        self.assertIsNone(clean["image"])
        self.assertEqual(clean["redactions"], 0)

    def test_normalize_requires_id_and_ts(self):
        with self.assertRaises(ValueError):
            core.normalize_agent(make_agent(updated_at="nope"), expected_id="astra-ui")
        record = make_agent()
        record.pop("id")
        with self.assertRaises(ValueError):
            core.normalize_agent(record)

    def test_normalize_status_and_invalid(self):
        clean, _ = core.normalize_agent(make_agent(status="WORKING"), expected_id="astra-ui")
        self.assertEqual(clean["status"], "working")
        with self.assertRaises(ValueError):
            core.normalize_agent(make_agent(status="sleeping"), expected_id="astra-ui")
        clean, warnings = core.normalize_agent(
            make_agent(status="sleeping"), expected_id="astra-ui", strict=False
        )
        self.assertEqual(clean["status"], "queued")
        self.assertTrue(any("invalid status" in w for w in warnings))

    def test_normalize_rejects_bad_counters(self):
        for value in (-1, True, "3", 1_000_001):
            with self.assertRaises(ValueError):
                core.normalize_agent(make_agent(jobs_started=value), expected_id="astra-ui")
        clean, warnings = core.normalize_agent(
            make_agent(jobs_started=-5), expected_id="astra-ui", strict=False
        )
        self.assertEqual(clean["jobs_started"], 0)
        self.assertTrue(any("jobs_started" in w for w in warnings))

    def test_normalize_activity_limits(self):
        with self.assertRaises(ValueError):
            core.normalize_agent(make_agent(activity="x" * 601), expected_id="astra-ui")
        clean, _ = core.normalize_agent(
            make_agent(activity="x" * 700), expected_id="astra-ui", strict=False
        )
        self.assertEqual(len(clean["activity"]), 600)
        self.assertTrue(clean["activity"].endswith("…"))

    def test_normalize_rejects_bad_image_name(self):
        for value in ("../secret.png", "sub/dir.png", "x.exe", ".png", "a b.png"):
            with self.assertRaises(ValueError):
                core.normalize_agent(make_agent(image=value), expected_id="astra-ui")

    def test_normalize_redacts_fields(self):
        clean, _ = core.normalize_agent(
            make_agent(activity="token sk-abcdefghijklmnopqrstuvwxyz"), expected_id="astra-ui"
        )
        self.assertNotIn("abcdefghijklmnop", clean["activity"])
        self.assertEqual(clean["redactions"], 1)

    def test_normalize_id_mismatch(self):
        with self.assertRaises(ValueError):
            core.normalize_agent(make_agent(), expected_id="other-agent")


    def test_clean_text_redacts_mismatched_private_key_end(self):
        text, n = core.clean_text(
            "prefix -----BEGIN RSA PRIVATE KEY-----\nSECRETBODY\n-----END CERTIFICATE-----",
            field="activity", max_chars=600, strict=True,
        )
        self.assertNotIn("SECRETBODY", text)
        self.assertIn("[REDACTED_PRIVATE_KEY]", text)
        self.assertGreaterEqual(n, 1)

    def test_clean_text_strips_c1_controls(self):
        text, _ = core.clean_text("a\u0085b\u009bc\u009cd\u009fe", field="activity", max_chars=600, strict=True)
        self.assertEqual(text, "abcde")

    def test_clean_text_strips_del_control_char(self):
        text, _ = core.clean_text("a\x7fb", field="activity", max_chars=600, strict=True)
        self.assertEqual(text, "ab")

    def test_clean_text_unclosed_private_key_marker(self):
        text, n = core.clean_text(
            "-----BEGIN RSA PRIVATE KEY----- AAAA", field="activity", max_chars=600, strict=False
        )
        self.assertEqual(text, "[REDACTED_PRIVATE_KEY]")
        self.assertGreaterEqual(n, 1)

    def test_reserved_windows_names_rejected(self):
        for value in ("con", "nul", "aux", "com1", "lpt9"):
            with self.assertRaises(ValueError):
                core.validate_agent_id(value)
        for value in ("con.png", "nul.jpg", "aux.gif", "lpt1.png"):
            with self.assertRaises(ValueError):
                core.validate_media_name(value)
        self.assertEqual(core.validate_media_name("foo..bar.png"), "foo..bar.png")


class MediaTest(unittest.TestCase):
    def test_magic_matches(self):
        self.assertTrue(core.magic_matches(".png", TINY_PNG[:16]))
        self.assertTrue(core.magic_matches(".gif", TINY_GIF[:16]))
        self.assertTrue(core.magic_matches(".jpg", TINY_JPG[:16]))
        self.assertTrue(core.magic_matches(".webp", b"RIFF" + b"\x00" * 4 + b"WEBP"))
        self.assertFalse(core.magic_matches(".png", b"not a png"))

    def test_publish_media_dedupes(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "shot.png"
            src.write_bytes(TINY_PNG)
            first = core.publish_media(Path(tmp) / "state", src)
            second = core.publish_media(Path(tmp) / "state", src)
            self.assertEqual(first, second)
            self.assertTrue(first.endswith(".png"))
            self.assertEqual(len(list((Path(tmp) / "state" / "media").glob("*.png"))), 1)

    def test_publish_media_rejects_bad_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_ext = Path(tmp) / "shot.txt"
            bad_ext.write_bytes(TINY_PNG)
            with self.assertRaises(ValueError):
                core.publish_media(Path(tmp) / "state", bad_ext)
            bad_magic = Path(tmp) / "fake.png"
            bad_magic.write_bytes(b"not really a png")
            with self.assertRaises(ValueError):
                core.publish_media(Path(tmp) / "state", bad_magic)
            too_big = Path(tmp) / "big.png"
            too_big.write_bytes(TINY_PNG + b"\x00" * 100)
            with self.assertRaises(ValueError):
                core.publish_media(Path(tmp) / "state", too_big, max_bytes=10)
            with self.assertRaises(ValueError):
                core.publish_media(Path(tmp) / "state", Path(tmp) / "missing.png")

    def test_media_path_blocks_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            (state / "media").mkdir()
            (state / "media" / "ok.png").write_bytes(TINY_PNG)
            (state / "secret.png").write_bytes(TINY_PNG)
            self.assertIsNotNone(core.media_path(state, "ok.png"))
            self.assertIsNone(core.media_path(state, "../secret.png"))
            self.assertIsNone(core.media_path(state, "sub/ok.png"))
            self.assertIsNone(core.media_path(state, "ok.json"))
            self.assertIsNone(core.media_path(state, "missing.png"))


    def test_publish_media_rejects_escaping_media_junction(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            state.mkdir()
            outside = Path(tmp) / "outside"
            outside.mkdir()
            shot = Path(tmp) / "shot.png"
            shot.write_bytes(TINY_PNG)
            media_link = state / "media"
            created = False
            if os.name == "nt":
                proc = subprocess.run(
                    ["cmd", "/c", "mklink", "/J", str(media_link), str(outside)],
                    capture_output=True, text=True,
                )
                created = proc.returncode == 0
            if not created:
                try:
                    os.symlink(outside, media_link, target_is_directory=True)
                    created = True
                except (OSError, NotImplementedError):
                    created = False
            if not created:
                self.skipTest("cannot create junction or symlink on this platform")
            try:
                with self.assertRaises(ValueError):
                    core.publish_media_info(state, shot)
                self.assertEqual(list(outside.glob("*.png")), [])
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code = wall_publish.main(
                        ["--state-dir", str(state), "--agent-id", "a", "--image", str(shot)]
                    )
                self.assertEqual(code, 2)
                self.assertEqual(list(outside.glob("*.png")), [])
            finally:
                try:
                    os.rmdir(media_link)
                except OSError:
                    pass

    def test_media_junction_escape_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            state.mkdir()
            outside = Path(tmp) / "outside"
            outside.mkdir()
            (outside / "secret.png").write_bytes(TINY_PNG)
            media_link = state / "media"
            created = False
            if os.name == "nt":
                proc = subprocess.run(
                    ["cmd", "/c", "mklink", "/J", str(media_link), str(outside)],
                    capture_output=True,
                    text=True,
                )
                created = proc.returncode == 0
            if not created:
                try:
                    os.symlink(outside, media_link, target_is_directory=True)
                    created = True
                except (OSError, NotImplementedError):
                    created = False
            if not created:
                self.skipTest("cannot create junction or symlink on this platform")
            try:
                self.assertIsNone(core.media_path(state, "secret.png"))
            finally:
                try:
                    os.rmdir(media_link)
                except OSError:
                    pass


    def test_prune_media_removes_unreferenced_after_grace(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)
            (state / "agents").mkdir()
            (state / "media").mkdir()
            (state / "agents" / "a.json").write_text(
                json.dumps(make_agent(id="a", image="keep.png", status="working")), encoding="utf-8"
            )
            keep = state / "media" / "keep.png"
            old = state / "media" / "old.png"
            fresh = state / "media" / "fresh.png"
            keep.write_bytes(TINY_PNG)
            old.write_bytes(TINY_PNG)
            fresh.write_bytes(TINY_PNG)
            os.utime(keep, (time.time() - 3600, time.time() - 3600))
            os.utime(old, (time.time() - 3600, time.time() - 3600))
            removed = core.prune_media(state, min_age_seconds=60)
            self.assertEqual(removed, ["old.png"])
            self.assertTrue(keep.exists())
            self.assertTrue(fresh.exists())
            removed2 = core.prune_media(state, min_age_seconds=0)
            self.assertIn("fresh.png", removed2)
            self.assertTrue(keep.exists())


class AtomicTest(unittest.TestCase):
    def test_atomic_write_json_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "agents" / "a.json"
            core.atomic_write_json(target, {"b": 1, "a": "中文"})
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), {"a": "中文", "b": 1})
            self.assertEqual(list(target.parent.glob("*.tmp")), [])

    def test_atomic_write_preserves_existing_on_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "a.json"
            target.write_text("old", encoding="utf-8")
            with mock.patch("os.replace", side_effect=OSError("disk full")):
                with self.assertRaises(OSError):
                    core.atomic_write_json(target, {"new": True})
            self.assertEqual(target.read_text(encoding="utf-8"), "old")
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])


class StateTest(unittest.TestCase):
    def write_state(self, base, agents):
        agents_dir = Path(base) / "agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        for agent in agents:
            (agents_dir / (agent["id"] + ".json")).write_text(
                json.dumps(agent, ensure_ascii=False), encoding="utf-8"
            )

    def test_load_state_counts_and_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_state(
                tmp,
                [
                    make_agent(id="a-working", status="working", updated_at="2026-12-17T03:40:00Z", jobs_started=2, jobs_finished=1),
                    make_agent(id="b-blocked", status="blocked", updated_at="2026-12-17T03:39:00Z", jobs_started=1, jobs_finished=0),
                    make_agent(id="c-done", status="done", updated_at="2026-12-16T00:00:00Z", jobs_started=1, jobs_finished=1),
                    make_agent(id="d-stale", status="working", updated_at="2026-12-17T03:00:00Z", jobs_started=1, jobs_finished=0),
                ],
            )
            state = core.load_state(tmp, stale_after=120, now=core.parse_ts("2026-12-17T03:40:30Z"))
            s = state["summary"]
            self.assertEqual(s["agents_total"], 4)
            self.assertEqual(s["working_now"], 1)
            self.assertEqual(s["blocked"], 1)
            self.assertEqual(s["done"], 1)
            self.assertEqual(s["stale"], 1)
            self.assertEqual(s["jobs_started"], 5)
            self.assertEqual(s["jobs_finished"], 2)
            by_id = {a["id"]: a for a in state["agents"]}
            self.assertTrue(by_id["d-stale"]["stale"])
            self.assertEqual(by_id["d-stale"]["effective_status"], "stale")
            self.assertEqual(by_id["c-done"]["effective_status"], "done")
            self.assertEqual(by_id["a-working"]["effective_status"], "working")

    def test_load_state_done_not_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_state(tmp, [make_agent(id="done-old", status="done", updated_at="2020-01-01T00:00:00Z")])
            state = core.load_state(tmp, stale_after=1, now=core.parse_ts("2026-12-17T03:40:00Z"))
            self.assertFalse(state["agents"][0]["stale"])
            self.assertEqual(state["summary"]["stale"], 0)

    def test_referenced_media_ignores_symlinked_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            (state / "agents").mkdir(parents=True)
            (state / "media").mkdir(parents=True)
            keep = state / "media" / "keep.png"
            keep.write_bytes(TINY_PNG)
            outside = Path(tmp) / "outside.json"
            outside.write_text(json.dumps(make_agent(id="leak", image="keep.png")), encoding="utf-8")
            try:
                os.symlink(outside, state / "agents" / "leak.json")
            except (OSError, NotImplementedError):
                self.skipTest("cannot create file symlink on this platform")
            self.assertNotIn("keep.png", core.referenced_media(state))
            removed = core.prune_media(state, min_age_seconds=0)
            self.assertIn("keep.png", removed)

    def test_load_state_rejects_symlinked_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            agents = state / "agents"
            agents.mkdir(parents=True)
            outside = Path(tmp) / "outside.json"
            outside.write_text(json.dumps(make_agent(id="leak", status="working")), encoding="utf-8")
            link = agents / "leak.json"
            try:
                os.symlink(outside, link)
            except (OSError, NotImplementedError):
                self.skipTest("cannot create file symlink on this platform")
            data = core.load_state(state, stale_after=600, now=core.parse_ts("2026-12-17T03:41:00Z"))
            self.assertEqual(data["agents"], [])
            self.assertTrue(any("symlink" in e["error"] for e in data["errors"]))

    def test_load_state_reports_bad_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents_dir = Path(tmp) / "agents"
            agents_dir.mkdir()
            (agents_dir / "bad.json").write_text("{not json", encoding="utf-8")
            (agents_dir / "list.json").write_text("[1,2]", encoding="utf-8")
            (agents_dir / "mismatch.json").write_text(json.dumps(make_agent(id="other")), encoding="utf-8")
            (agents_dir / "bad.name.json").write_text(json.dumps(make_agent(id="bad.name")), encoding="utf-8")
            (agents_dir / "huge.json").write_text("{" + " " * (core.MAX_AGENT_JSON_BYTES + 10) + "}", encoding="utf-8")
            (agents_dir / ".hidden.json").write_text(json.dumps(make_agent(id="hidden")), encoding="utf-8")
            (agents_dir / "notes.txt").write_text("ignored", encoding="utf-8")
            state = core.load_state(tmp, now=1797500000.0)
            self.assertEqual(state["agents"], [])
            self.assertEqual(len(state["errors"]), 5)
            self.assertEqual(state["summary"]["errors"], 5)

    def test_load_state_nonstrict_image_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_state(tmp, [make_agent(id="a", image="../evil.png", status="working")])
            state = core.load_state(tmp, stale_after=10**9, now=1797500000.0)
            self.assertEqual(len(state["agents"]), 1)
            self.assertIsNone(state["agents"][0]["image"])
            self.assertTrue(any("invalid image" in w["warning"] for w in state["warnings"]))

    def test_load_state_redacts_on_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_state(tmp, [make_agent(id="a", activity="key sk-abcdefghijklmnopqrstuvwxyz", status="working")])
            state = core.load_state(tmp, stale_after=10**9, now=1797500000.0)
            self.assertNotIn("abcdefghijklmnop", state["agents"][0]["activity"])
            self.assertEqual(state["agents"][0]["redactions"], 1)

    def test_load_state_missing_dir(self):
        state = core.load_state(Path(tempfile.gettempdir()) / "definitely-missing-live-wall-dir")
        self.assertEqual(state["agents"], [])
        self.assertEqual(state["summary"]["agents_total"], 0)

    def test_load_state_sorted(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_state(tmp, [make_agent(id="zeta"), make_agent(id="alpha"), make_agent(id="mid")])
            state = core.load_state(tmp, stale_after=10**9, now=1797500000.0)
            self.assertEqual([a["id"] for a in state["agents"]], ["alpha", "mid", "zeta"])

    def test_markdown_escapes_injection(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_state(tmp, [make_agent(id="x", activity="![track](https://example.invalid/p.gif) <img src=x>", status="working")])
            state = core.load_state(tmp, stale_after=600, now=core.parse_ts("2026-12-17T03:41:00Z"))
            md = core.state_to_markdown(state)
            self.assertNotIn("![track](https://", md)
            self.assertNotIn("<img src=x>", md)
            self.assertIn("\\!\\[track\\]", md)
            self.assertIn("&lt;img src=x&gt;", md)

    def test_markdown_escapes_pipes_and_newlines(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_state(tmp, [make_agent(id="a", activity="line1 | pipe\nline2", status="working")])
            state = core.load_state(tmp, stale_after=10**9, now=1797500000.0)
            md = core.state_to_markdown(state)
            self.assertIn("line1 \\| pipe line2", md)
            self.assertIn("Working now: 1 / 1 agents", md)

    def test_loopback_host(self):
        for host in ("127.0.0.1", "localhost", "::1", "[::1]"):
            self.assertTrue(core.is_loopback_host(host))
        for host in ("0.0.0.0", "192.168.1.5", "example.com", "", None):
            self.assertFalse(core.is_loopback_host(host))


    def test_load_state_rejects_escaping_agents_junction(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            state.mkdir()
            outside = Path(tmp) / "outside"
            outside.mkdir()
            (outside / "a.json").write_text(json.dumps(make_agent(id="a")), encoding="utf-8")
            agents_link = state / "agents"
            created = False
            if os.name == "nt":
                proc = subprocess.run(["cmd", "/c", "mklink", "/J", str(agents_link), str(outside)], capture_output=True, text=True)
                created = proc.returncode == 0
            if not created:
                try:
                    os.symlink(outside, agents_link, target_is_directory=True)
                    created = True
                except (OSError, NotImplementedError):
                    created = False
            if not created:
                self.skipTest("cannot create junction or symlink on this platform")
            try:
                state_data = core.load_state(state, now=1797500000.0)
                self.assertEqual(state_data["agents"], [])
                self.assertTrue(any("agents directory escapes" in e["error"] for e in state_data["errors"]))
            finally:
                try:
                    os.rmdir(agents_link)
                except OSError:
                    pass

    def test_load_state_redacts_long_pem_before_truncate(self):
        with tempfile.TemporaryDirectory() as tmp:
            pem = "-----BEGIN RSA PRIVATE KEY-----\n" + "A" * 900 + "\n-----END RSA PRIVATE KEY-----"
            self.write_state(tmp, [make_agent(id="pem", activity=pem, status="working")])
            state = core.load_state(tmp, stale_after=600, now=core.parse_ts("2026-12-17T03:41:00Z"))
            self.assertEqual(state["agents"][0]["activity"], "[REDACTED_PRIVATE_KEY]")
            self.assertNotIn("AAAA", state["agents"][0]["activity"])

    def test_load_state_handles_utf8_bom(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents_dir = Path(tmp) / "agents"
            agents_dir.mkdir()
            payload = json.dumps(make_agent(id="bom-agent", status="working"), ensure_ascii=False)
            (agents_dir / "bom-agent.json").write_text("\ufeff" + payload, encoding="utf-8")
            state = core.load_state(tmp, stale_after=600, now=core.parse_ts("2026-12-17T03:41:00Z"))
            self.assertEqual(state["summary"]["errors"], 0)
            self.assertEqual(state["agents"][0]["id"], "bom-agent")

    def test_blocked_stale_count_consistency(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write_state(
                tmp,
                [
                    make_agent(id="fresh-blocked", status="blocked", updated_at="2026-12-17T03:40:00Z"),
                    make_agent(id="old-blocked", status="blocked", updated_at="2020-01-01T00:00:00Z"),
                ],
            )
            state = core.load_state(tmp, stale_after=120, now=core.parse_ts("2026-12-17T03:40:30Z"))
            self.assertEqual(state["summary"]["blocked"], 1)
            self.assertEqual(state["summary"]["stale"], 1)
            by_id = {a["id"]: a for a in state["agents"]}
            self.assertEqual(by_id["old-blocked"]["effective_status"], "stale")

    def test_stale_after_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in (0, -1, float("nan"), float("inf")):
                with self.assertRaises(ValueError):
                    core.load_state(tmp, stale_after=value)


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.state_dir = Path(cls.tmp.name)
        agents_dir = cls.state_dir / "agents"
        agents_dir.mkdir(parents=True)
        (cls.state_dir / "media").mkdir()
        (cls.state_dir / "media" / "ok.png").write_bytes(TINY_PNG)
        record = make_agent(
            id="astra-ui",
            activity="<script>alert(1)</script> working",
            image="ok.png",
            updated_at=core.utc_now(),
        )
        (agents_dir / "astra-ui.json").write_text(json.dumps(record), encoding="utf-8")
        (agents_dir / "broken.json").write_text("{bad", encoding="utf-8")
        cls.server = wall_server.create_server(cls.state_dir, host="127.0.0.1", port=0, stale_after=120, quiet=True)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)
        cls.tmp.cleanup()

    def request(self, path, method="GET"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path)
        resp = conn.getresponse()
        body = resp.read()
        headers = dict((k.lower(), v) for k, v in resp.getheaders())
        conn.close()
        return resp.status, headers, body

    def test_root_html_and_headers(self):
        status, headers, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["content-type"])
        self.assertIn("default-src 'self'", headers["content-security-policy"])
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        self.assertIn(b"Live wall", body)

    def test_api_state_json(self):
        status, headers, body = self.request("/api/state")
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["content-type"])
        self.assertEqual(headers["cache-control"], "no-store")
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data["summary"]["agents_total"], 1)
        self.assertEqual(data["summary"]["errors"], 1)
        self.assertEqual(data["agents"][0]["activity"], "<script>alert(1)</script> working")

    def test_api_digest_markdown(self):
        status, headers, body = self.request("/api/digest")
        self.assertEqual(status, 200)
        self.assertIn("text/markdown", headers["content-type"])
        self.assertIn("Agent Live Wall Digest", body.decode("utf-8"))

    def test_api_health(self):
        status, _, body = self.request("/api/health")
        self.assertEqual(status, 200)
        data = json.loads(body.decode("utf-8"))
        self.assertEqual(data, {"ok": True, "degraded": True, "agents": 1, "errors": 1})

    def test_media_get_and_head(self):
        status, headers, body = self.request("/media/ok.png")
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "image/png")
        self.assertEqual(body, TINY_PNG)
        status, headers, body = self.request("/media/ok.png", method="HEAD")
        self.assertEqual(status, 200)
        self.assertEqual(body, b"")
        self.assertEqual(headers["content-length"], str(len(TINY_PNG)))

    def test_media_traversal_blocked(self):
        for path in (
            "/media/../agents/astra-ui.json",
            "/media/%2e%2e%2fagents%2fastra-ui.json",
            "/media/..%5cagents%5castra-ui.json",
            "/media/",
            "/media/sub/ok.png",
        ):
            status, _, _ = self.request(path)
            self.assertEqual(status, 404, path)

    def test_media_disallowed_ext_and_missing(self):
        (self.state_dir / "media" / "leak.json").write_text("{}", encoding="utf-8")
        self.assertEqual(self.request("/media/leak.json")[0], 404)
        self.assertEqual(self.request("/media/missing.png")[0], 404)

    def test_unknown_route_404(self):
        self.assertEqual(self.request("/api/nope")[0], 404)
        self.assertEqual(self.request("/../etc/passwd")[0], 404)

    def test_host_header_dns_rebinding_blocked(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", "/api/state", headers={"Host": "evil.example:8777"})
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        self.assertEqual(resp.status, 403)
        self.assertIn(b"forbidden host", body)
        status, _, _ = self.request("/api/state")
        self.assertEqual(status, 200)

    def test_host_header_missing_rejected(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.putrequest("GET", "/api/state", skip_host=True)
        conn.putheader("Connection", "close")
        conn.endheaders()
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        self.assertEqual(resp.status, 403)
        self.assertIn(b"forbidden host", body)

    def test_html_does_not_embed_state_or_innerhtml(self):
        _, _, body = self.request("/")
        html = body.decode("utf-8")
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn("innerHTML", html)
        self.assertIn("textContent", html)
        self.assertIn("replaceChildren", html)
        self.assertIn("removeChild", html)
        self.assertIn("appendChild", html)


class CliTest(unittest.TestCase):
    def run_cli(self, module, args, cwd):
        env = dict(os.environ)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [sys.executable, str(SCRIPTS / module)] + args,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=env,
        )

    def test_publish_creates_and_increments(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self.run_cli(
                "wall_publish.py",
                [
                    "--state-dir", str(Path(tmp) / "state"),
                    "--agent-id", "astra-ui",
                    "--name", "Astra UI",
                    "--status", "working",
                    "--activity", "Building the wall page",
                    "--model", "gpt-6.3-astra",
                    "--role", "UI helper",
                    "--job", "live-wall",
                    "--started", "2",
                    "--finished", "1",
                    "--now", "2026-12-17T03:40:00Z",
                ],
                tmp,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            receipt = json.loads(p.stdout)
            self.assertTrue(receipt["ok"])
            self.assertEqual(receipt["agent"]["jobs_started"], 2)
            p2 = self.run_cli(
                "wall_publish.py",
                [
                    "--state-dir", str(Path(tmp) / "state"),
                    "--agent-id", "astra-ui",
                    "--add-started", "1",
                    "--add-finished", "1",
                    "--status", "done",
                    "--now", "2026-12-17T03:41:00Z",
                ],
                tmp,
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)
            receipt2 = json.loads(p2.stdout)
            self.assertEqual(receipt2["agent"]["jobs_started"], 3)
            self.assertEqual(receipt2["agent"]["jobs_finished"], 2)
            self.assertEqual(receipt2["agent"]["activity"], "Building the wall page")
            self.assertEqual(receipt2["agent"]["status"], "done")

    def test_publish_invalid_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self.run_cli("wall_publish.py", ["--state-dir", tmp, "--agent-id", "Bad/Id"], tmp)
            self.assertEqual(p.returncode, 2)
            p = self.run_cli(
                "wall_publish.py",
                ["--state-dir", tmp, "--agent-id", "ok", "--status", "sleeping"],
                tmp,
            )
            self.assertEqual(p.returncode, 2)

    def test_publish_conflicting_flags_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self.run_cli(
                "wall_publish.py",
                ["--state-dir", tmp, "--agent-id", "ok", "--started", "1", "--add-started", "1"],
                tmp,
            )
            self.assertEqual(p.returncode, 2)
            p = self.run_cli(
                "wall_publish.py",
                ["--state-dir", tmp, "--agent-id", "ok", "--add-started", "-1"],
                tmp,
            )
            self.assertEqual(p.returncode, 2)

    def test_publish_image_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = Path(tmp) / "shot.png"
            shot.write_bytes(TINY_PNG)
            state = str(Path(tmp) / "state")
            p = self.run_cli(
                "wall_publish.py",
                ["--state-dir", state, "--agent-id", "ok", "--image", str(shot)],
                tmp,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            image = json.loads(p.stdout)["agent"]["image"]
            self.assertTrue(image.startswith("shot-") and image.endswith(".png"))
            self.assertTrue((Path(state) / "media" / image).is_file())
            p2 = self.run_cli(
                "wall_publish.py",
                ["--state-dir", state, "--agent-id", "ok", "--clear-image"],
                tmp,
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)
            self.assertIsNone(json.loads(p2.stdout)["agent"]["image"])

    def test_digest_fail_on_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "state")
            self.run_cli(
                "wall_publish.py",
                [
                    "--state-dir", state, "--agent-id", "ok", "--status", "working",
                    "--now", "2026-12-17T03:00:00Z",
                ],
                tmp,
            )
            p = self.run_cli(
                "wall_digest.py",
                ["--state-dir", state, "--stale-after", "60", "--now", "2026-12-17T03:10:00Z", "--fail-on", "stale"],
                tmp,
            )
            self.assertEqual(p.returncode, 2)
            self.assertIn("Working now: 0 / 1 agents", p.stdout)
            p2 = self.run_cli(
                "wall_digest.py",
                ["--state-dir", state, "--stale-after", "60", "--now", "2026-12-17T03:00:30Z", "--fail-on", "stale"],
                tmp,
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)

    def test_digest_fail_on_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "state")
            self.run_cli(
                "wall_publish.py",
                ["--state-dir", state, "--agent-id", "ok", "--status", "blocked"],
                tmp,
            )
            p = self.run_cli("wall_digest.py", ["--state-dir", state, "--fail-on", "blocked"], tmp)
            self.assertEqual(p.returncode, 2)

    def test_digest_json_and_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "state")
            self.run_cli(
                "wall_publish.py",
                ["--state-dir", state, "--agent-id", "ok", "--status", "done"],
                tmp,
            )
            out = str(Path(tmp) / "digest.md")
            p = self.run_cli("wall_digest.py", ["--state-dir", state, "--json", "--out", out], tmp)
            self.assertEqual(p.returncode, 0, p.stderr)
            data = json.loads(p.stdout)
            self.assertEqual(data["summary"]["done"], 1)
            self.assertTrue(Path(out).is_file())
            self.assertEqual(json.loads(Path(out).read_text(encoding="utf-8"))["summary"]["done"], 1)

    def test_digest_accepts_now_literal(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "state")
            self.run_cli("wall_publish.py", ["--state-dir", state, "--agent-id", "ok", "--status", "done"], tmp)
            p = self.run_cli("wall_digest.py", ["--state-dir", state, "--now", "now"], tmp)
            self.assertEqual(p.returncode, 0, p.stderr)

    def test_digest_bad_now(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self.run_cli("wall_digest.py", ["--state-dir", tmp, "--now", "bad"], tmp)
            self.assertEqual(p.returncode, 2)

    def test_create_server_refuses_non_loopback(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                wall_server.create_server(Path(tmp), host="0.0.0.0", port=0)
            srv = wall_server.create_server(Path(tmp), host="0.0.0.0", port=0, allow_non_loopback=True)
            try:
                self.assertEqual(srv.server_address[0], "0.0.0.0")
            finally:
                srv.server_close()

    def test_server_refuses_non_loopback(self):
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = wall_server.main(["--state-dir", tmp, "--host", "0.0.0.0", "--port", "0"])
            self.assertEqual(code, 2)
            self.assertIn("refusing non-loopback", stderr.getvalue())

    def test_server_rejects_bad_stale_after(self):
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = wall_server.main(["--state-dir", tmp, "--stale-after", "0", "--port", "0"])
            self.assertEqual(code, 2)

    def test_digest_fail_on_comma_and_any(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "state")
            self.run_cli(
                "wall_publish.py",
                ["--state-dir", state, "--agent-id", "old", "--status", "working", "--now", "2020-01-01T00:00:00Z"],
                tmp,
            )
            self.run_cli(
                "wall_publish.py",
                ["--state-dir", state, "--agent-id", "blk", "--status", "blocked", "--now", "2026-12-17T03:40:00Z"],
                tmp,
            )
            base = ["--state-dir", state, "--now", "2026-12-17T03:40:30Z", "--stale-after", "120"]
            self.assertEqual(self.run_cli("wall_digest.py", base + ["--fail-on", "any"], tmp).returncode, 2)
            self.assertEqual(self.run_cli("wall_digest.py", base + ["--fail-on", "stale,errors"], tmp).returncode, 2)
            self.assertEqual(self.run_cli("wall_digest.py", base + ["--fail-on", "blocked"], tmp).returncode, 2)
            self.assertEqual(self.run_cli("wall_digest.py", base + ["--fail-on", "errors"], tmp).returncode, 0)
            self.assertEqual(self.run_cli("wall_digest.py", base + ["--fail-on", "none"], tmp).returncode, 0)
            self.assertEqual(self.run_cli("wall_digest.py", base + ["--fail-on", "bogus"], tmp).returncode, 2)

    def test_digest_rejects_non_finite_ttl(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in ("nan", "inf", "0", "-1"):
                p = self.run_cli("wall_digest.py", ["--state-dir", tmp, "--stale-after", value], tmp)
                self.assertEqual(p.returncode, 2, value)

    def test_server_rejects_non_finite_ttl(self):
        with tempfile.TemporaryDirectory() as tmp:
            for value in ("nan", "inf", "0", "-1"):
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code = wall_server.main(["--state-dir", tmp, "--stale-after", value, "--port", "0"])
                self.assertEqual(code, 2, value)
            with self.assertRaises(ValueError):
                wall_server.create_server(Path(tmp), port=0, stale_after=float("inf"))

    def test_publish_preserves_fields_from_bom_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents = Path(tmp) / "agents"
            agents.mkdir()
            payload = json.dumps(make_agent(id="ok", activity="keep this", jobs_started=2), ensure_ascii=False)
            (agents / "ok.json").write_text("\ufeff" + payload, encoding="utf-8")
            p = self.run_cli(
                "wall_publish.py",
                ["--state-dir", tmp, "--agent-id", "ok", "--add-started", "1"],
                tmp,
            )
            self.assertEqual(p.returncode, 0, p.stderr)
            receipt = json.loads(p.stdout)
            self.assertEqual(receipt["agent"]["activity"], "keep this")
            self.assertEqual(receipt["agent"]["jobs_started"], 3)
            self.assertNotIn("warning: replacing unreadable", p.stderr)

    def test_publish_validation_does_not_copy_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            shot = Path(tmp) / "shot.png"
            shot.write_bytes(TINY_PNG)
            state = Path(tmp) / "state"
            p = self.run_cli(
                "wall_publish.py",
                ["--state-dir", str(state), "--agent-id", "ok", "--status", "sleeping", "--image", str(shot)],
                tmp,
            )
            self.assertEqual(p.returncode, 2)
            self.assertFalse((state / "media").exists())

    def test_digest_out_leaves_no_tmp(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "state")
            self.run_cli("wall_publish.py", ["--state-dir", state, "--agent-id", "ok", "--status", "done"], tmp)
            out = Path(tmp) / "digest.md"
            p = self.run_cli("wall_digest.py", ["--state-dir", state, "--out", str(out)], tmp)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])

    def test_publish_prunes_old_media_and_keeps_referenced(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            shot1 = Path(tmp) / "one.png"
            shot2 = Path(tmp) / "two.png"
            shot3 = Path(tmp) / "three.png"
            shot1.write_bytes(TINY_PNG)
            shot2.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 40)
            shot3.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x01" * 40)
            p1 = self.run_cli(
                "wall_publish.py",
                ["--state-dir", str(state), "--agent-id", "a", "--image", str(shot1)],
                tmp,
            )
            self.assertEqual(p1.returncode, 0, p1.stderr)
            name1 = json.loads(p1.stdout)["agent"]["image"]
            p2 = self.run_cli(
                "wall_publish.py",
                ["--state-dir", str(state), "--agent-id", "b", "--image", str(shot1)],
                tmp,
            )
            self.assertEqual(p2.returncode, 0, p2.stderr)
            old_path = state / "media" / name1
            old_time = time.time() - 3600
            os.utime(old_path, (old_time, old_time))
            p3 = self.run_cli(
                "wall_publish.py",
                ["--state-dir", str(state), "--agent-id", "a", "--image", str(shot2)],
                tmp,
            )
            self.assertEqual(p3.returncode, 0, p3.stderr)
            self.assertTrue(old_path.exists(), "shared image must be kept")
            os.utime(old_path, (old_time, old_time))
            p4 = self.run_cli(
                "wall_publish.py",
                ["--state-dir", str(state), "--agent-id", "b", "--image", str(shot3)],
                tmp,
            )
            self.assertEqual(p4.returncode, 0, p4.stderr)
            self.assertFalse(old_path.exists(), "unreferenced old image must be pruned")
            self.assertEqual(len(list((state / "media").glob("*.png"))), 2)

    def test_concurrent_publish_increments_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "state")
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            procs = []
            for _ in range(8):
                procs.append(
                    subprocess.Popen(
                        [
                            sys.executable,
                            str(SCRIPTS / "wall_publish.py"),
                            "--state-dir", state,
                            "--agent-id", "race",
                            "--add-started", "1",
                        ],
                        cwd=tmp,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding="utf-8",
                        env=env,
                    )
                )
            for proc in procs:
                out, err = proc.communicate(timeout=30)
                self.assertEqual(proc.returncode, 0, err)
            record = json.loads((Path(state) / "agents" / "race.json").read_text(encoding="utf-8"))
            self.assertEqual(record["jobs_started"], 8)

    def test_publish_write_failure_keeps_other_inflight_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            media = state / "media"
            media.mkdir(parents=True)
            (media / "inflight.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x09" * 20)
            shot = Path(tmp) / "new.png"
            shot.write_bytes(TINY_PNG)
            stderr = io.StringIO()
            with mock.patch("wall_publish.atomic_write_json", side_effect=OSError("disk full")):
                with contextlib.redirect_stderr(stderr):
                    code = wall_publish.main(
                        ["--state-dir", str(state), "--agent-id", "a", "--image", str(shot)]
                    )
            self.assertEqual(code, 1)
            self.assertTrue((media / "inflight.png").exists())
            self.assertEqual([p.name for p in media.glob("*.png")], ["inflight.png"])

    def test_publish_write_failure_keeps_shared_new_media(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            (state / "agents").mkdir(parents=True)
            (state / "media").mkdir(parents=True)
            digest = hashlib.sha256(TINY_PNG).hexdigest()[:16]
            shared_name = "new-" + digest + ".png"
            (state / "media" / shared_name).write_bytes(TINY_PNG)
            (state / "agents" / "b.json").write_text(
                json.dumps(make_agent(id="b", image=shared_name, status="working")), encoding="utf-8"
            )
            shot = Path(tmp) / "new.png"
            shot.write_bytes(TINY_PNG)
            stderr = io.StringIO()
            with mock.patch("wall_publish.atomic_write_json", side_effect=OSError("disk full")):
                with contextlib.redirect_stderr(stderr):
                    code = wall_publish.main(
                        ["--state-dir", str(state), "--agent-id", "a", "--image", str(shot)]
                    )
            self.assertEqual(code, 1)
            self.assertTrue((state / "media" / shared_name).exists())

    def test_file_lock_rejects_symlinked_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            locks = Path(tmp) / "locks"
            locks.mkdir()
            outside = Path(tmp) / "outside.txt"
            outside.write_bytes(b"")
            link = locks / "a.agent.lock"
            try:
                os.symlink(outside, link)
            except (OSError, NotImplementedError):
                self.skipTest("cannot create file symlink on this platform")
            with self.assertRaises(ValueError):
                with core.file_lock(link):
                    pass
            self.assertEqual(outside.read_bytes(), b"")

    def test_file_lock_contention_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock_path = Path(tmp) / "a.lock"
            with core.file_lock(lock_path):
                with self.assertRaises(TimeoutError):
                    with core.file_lock(lock_path, timeout=0.15):
                        pass

    def test_concurrent_failed_and_successful_publish_same_image(self):
        import threading
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            shot = Path(tmp) / "same.png"
            shot.write_bytes(TINY_PNG)
            orig = wall_publish.atomic_write_json
            def flaky(path, data):
                if Path(path).stem == "a":
                    raise OSError("disk full")
                return orig(path, data)
            wall_publish.atomic_write_json = flaky
            try:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    for _ in range(5):
                        results = {}
                        def run(agent_id):
                            results[agent_id] = wall_publish.main(
                                ["--state-dir", str(state), "--agent-id", agent_id, "--image", str(shot)]
                            )
                        t1 = threading.Thread(target=run, args=("a",))
                        t2 = threading.Thread(target=run, args=("b",))
                        t1.start(); t2.start(); t1.join(); t2.join()
                        self.assertEqual(results.get("a"), 1)
                        self.assertEqual(results.get("b"), 0)
                        rec_b = json.loads((state / "agents" / "b.json").read_text(encoding="utf-8"))
                        self.assertTrue((state / "media" / rec_b["image"]).is_file())
                        (state / "agents" / "b.json").unlink()
            finally:
                wall_publish.atomic_write_json = orig

    def test_publish_rejects_symlinked_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            agents = state / "agents"
            agents.mkdir(parents=True)
            outside = Path(tmp) / "outside.json"
            outside.write_text(json.dumps(make_agent(id="leak", status="working")), encoding="utf-8")
            before = outside.read_text(encoding="utf-8")
            link = agents / "leak.json"
            try:
                os.symlink(outside, link)
            except (OSError, NotImplementedError):
                self.skipTest("cannot create file symlink on this platform")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = wall_publish.main(["--state-dir", str(state), "--agent-id", "leak", "--status", "done"])
            self.assertEqual(code, 2)
            self.assertEqual(outside.read_text(encoding="utf-8"), before)

    def test_publish_rejects_escaping_agents_junction(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp) / "state"
            state.mkdir()
            outside = Path(tmp) / "outside"
            outside.mkdir()
            agents_link = state / "agents"
            created = False
            if os.name == "nt":
                proc = subprocess.run(["cmd", "/c", "mklink", "/J", str(agents_link), str(outside)], capture_output=True, text=True)
                created = proc.returncode == 0
            if not created:
                try:
                    os.symlink(outside, agents_link, target_is_directory=True)
                    created = True
                except (OSError, NotImplementedError):
                    created = False
            if not created:
                self.skipTest("cannot create junction or symlink on this platform")
            try:
                stderr = io.StringIO()
                with contextlib.redirect_stderr(stderr):
                    code = wall_publish.main(["--state-dir", str(state), "--agent-id", "a"])
                self.assertEqual(code, 2)
                self.assertEqual(list(outside.glob("*.json")), [])
            finally:
                try:
                    os.rmdir(agents_link)
                except OSError:
                    pass

    def test_publish_agent_named_media_does_not_deadlock(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = str(Path(tmp) / "state")
            out = io.StringIO()
            err = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = wall_publish.main(["--state-dir", state, "--agent-id", "media"])
            self.assertEqual(code, 0, err.getvalue())
            self.assertTrue((Path(state) / "agents" / "media.json").is_file())
            self.assertTrue((Path(state) / ".locks" / "media.agent.lock").is_file())

    def test_port_out_of_range_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = wall_server.main(["--state-dir", tmp, "--port", "65536"])
            self.assertEqual(code, 2)
            with self.assertRaises(ValueError):
                wall_server.create_server(Path(tmp), port=65536)
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            proc = subprocess.run(
                [sys.executable, str(ROOT / "examples" / "run_demo.py"), "--no-serve", "--port", "65536"],
                cwd=tmp,
                capture_output=True,
                text=True,
                encoding="utf-8",
                env=env,
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("--port", proc.stderr)

    def test_run_demo_rejects_non_finite_ttl(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ)
            env["PYTHONIOENCODING"] = "utf-8"
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            for value in ("nan", "inf", "0"):
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "examples" / "run_demo.py"),
                        "--no-serve",
                        "--stale-after", value,
                    ],
                    cwd=tmp,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    env=env,
                )
                self.assertEqual(proc.returncode, 2, value)
                self.assertIn("stale_after", proc.stderr)

    def test_publish_replaces_corrupt_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            agents = Path(tmp) / "agents"
            agents.mkdir()
            (agents / "ok.json").write_text("{bad", encoding="utf-8")
            p = self.run_cli("wall_publish.py", ["--state-dir", tmp, "--agent-id", "ok"], tmp)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("warning: replacing unreadable existing record", p.stderr)
            data = json.loads((agents / "ok.json").read_text(encoding="utf-8"))
            self.assertEqual(data["id"], "ok")


if __name__ == "__main__":
    unittest.main(verbosity=2)
