"""Exercise atomic approvals and callback recovery against an isolated SQLite tool."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading

CRASH_EXIT = 71


@dataclass(frozen=True)
class Proposal:
    target: str
    expected_revision: str
    width: int

    def digest(self):
        data = json.dumps([self.target, self.expected_revision, self.width], separators=(",", ":"))
        return hashlib.sha256(data.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Approval:
    digest: str
    expires_at: int


class Rejected(ValueError):
    pass


class UnknownWrite(TimeoutError):
    pass


class MockTool:
    def __init__(self, db):
        self.db = db

    def lookup(self, key, proposal):
        with closing(sqlite3.connect(self.db)) as conn:
            return self.receipt(conn, key, proposal)

    @staticmethod
    def receipt(conn, key, proposal):
        record = conn.execute("SELECT digest, receipt FROM effects WHERE key = ?", (key,)).fetchone()
        if record and record[0] != proposal.digest():
            raise Rejected("key reused with a different proposal")
        return record[1] if record else None

    def apply(self, key, proposal, approval, now):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")
            existing = self.receipt(conn, key, proposal)
            if existing:
                return existing
            if approval.digest != proposal.digest() or now >= approval.expires_at:
                raise Rejected("approval is expired or covers different inputs")
            revision = f"{proposal.expected_revision}+{proposal.digest()[:12]}"
            changed = conn.execute(
                "UPDATE assets SET revision = ?, width = ? WHERE id = ? AND revision = ?",
                (revision, proposal.width, proposal.target, proposal.expected_revision),
            )
            if changed.rowcount != 1:
                raise Rejected("destination revision changed")
            receipt = f"{proposal.target}@{revision}"
            conn.execute("INSERT INTO effects VALUES (?, ?, ?)", (key, proposal.digest(), receipt))
            return receipt


def setup(root):
    remote = root / "remote.db"
    local = root / "local.db"
    with closing(sqlite3.connect(remote)) as conn, conn:
        conn.executescript("""
            CREATE TABLE assets(id TEXT PRIMARY KEY, revision TEXT, width INTEGER);
            INSERT INTO assets VALUES ('sword', 'a17', 768);
            CREATE TABLE effects(key TEXT PRIMARY KEY, digest TEXT NOT NULL, receipt TEXT NOT NULL);
        """)
    with closing(sqlite3.connect(local)) as conn, conn:
        conn.executescript("""
            CREATE TABLE intent(key TEXT PRIMARY KEY, digest TEXT NOT NULL);
            CREATE TABLE verification(key TEXT PRIMARY KEY, receipt TEXT NOT NULL);
        """)
    return remote, local


def verify_and_record(remote, local, key, proposal, receipt):
    with closing(sqlite3.connect(remote)) as conn:
        item = conn.execute("SELECT revision, width FROM assets WHERE id = ?", (proposal.target,)).fetchone()
    if not item or (f"{proposal.target}@{item[0]}", item[1]) != (receipt, proposal.width):
        raise Rejected("receipt could not be independently verified")
    with closing(sqlite3.connect(local)) as conn, conn:
        inserted = conn.execute("INSERT OR IGNORE INTO verification VALUES (?, ?)", (key, receipt))
        return bool(inserted.rowcount)


def check(condition, summary):
    if not condition:
        raise AssertionError(summary)
    print(json.dumps({"id": summary, "status": "pass"}))


def must_reject(action, expected):
    try:
        action()
    except Rejected as error:
        if expected in str(error):
            return
        raise
    raise AssertionError(f"unexpected acceptance: {expected}")


def reconcile_unknown(operation, lookup=None):
    try:
        return {"status": "effect_observed", "receipt": operation()}
    except UnknownWrite:
        found = lookup() if lookup else None
        if found:
            return {"status": "effect_observed", "receipt": found}
        return {"status": "needs_human_reconciliation"}


def run_demo():
    proposal = Proposal("sword", "a17", 512)
    approval = Approval(proposal.digest(), 20)
    key = "northstar-sandbox-a17-sword"

    with tempfile.TemporaryDirectory(prefix="asset-resume-") as name:
        remote, local = setup(Path(name))
        with closing(sqlite3.connect(local)) as conn, conn:
            conn.execute("INSERT INTO intent VALUES (?, ?)", (key, proposal.digest()))

        crashed = subprocess.run(
            [sys.executable, __file__, "--crash-after-commit", str(remote)],
            check=False, capture_output=True,
        )
        check(crashed.returncode == CRASH_EXIT, "crash_after_commit")
        tool = MockTool(remote)

        with closing(sqlite3.connect(local)) as conn:
            check(conn.execute("SELECT COUNT(*) FROM verification").fetchone() == (0,), "local_receipt_absent")

        barrier = threading.Barrier(2, timeout=5)

        def callback():
            barrier.wait()
            receipt = tool.lookup(key, proposal)
            if receipt is None:
                raise AssertionError("tool has no receipt after commit")
            return receipt, verify_and_record(remote, local, key, proposal, receipt)

        with ThreadPoolExecutor(max_workers=2) as workers:
            first, second = workers.submit(callback), workers.submit(callback)
            outcomes = [first.result(), second.result()]

        check(outcomes[0][0] == outcomes[1][0] and sum(x[1] for x in outcomes) == 1,
              "duplicate_callbacks_reuse_receipt")
        with closing(sqlite3.connect(remote)) as conn:
            check(conn.execute("SELECT COUNT(*) FROM effects").fetchone() == (1,), "one_backend_effect")
        must_reject(lambda: tool.apply(key, Proposal("sword", "a17", 480), approval, 10), "key reused")
        check(True, "same_key_different_proposal_rejected")

    with tempfile.TemporaryDirectory(prefix="asset-race-") as name:
        remote, _ = setup(Path(name))
        tool = MockTool(remote)
        with closing(sqlite3.connect(remote)) as conn, conn:
            old_revision = conn.execute("SELECT revision FROM assets WHERE id = 'sword'").fetchone()[0]
            if old_revision != "a17":
                raise AssertionError("scenario must observe the approved revision before the race")
            conn.execute("UPDATE assets SET revision = 'a18' WHERE id = 'sword'")
        must_reject(lambda: tool.apply(key, proposal, approval, 10), "revision changed")
        must_reject(lambda: tool.apply(key, Proposal("sword", "a18", 512), approval, 10), "approval")
        new_proposal = Proposal("sword", "a18", 512)
        must_reject(lambda: tool.apply(key, new_proposal, Approval(new_proposal.digest(), 20), 20), "expired")
        with closing(sqlite3.connect(remote)) as conn:
            changed = conn.execute("SELECT revision, width FROM assets WHERE id = 'sword'").fetchone()
            effects = conn.execute("SELECT COUNT(*) FROM effects").fetchone()
        check(changed == ("a18", 768) and effects == (0,), "approval_race_and_expiry_no_effect")

    attempts = []

    def ambiguous():
        attempts.append(1)
        raise UnknownWrite("tool timed out with unknown result")

    result = reconcile_unknown(ambiguous)
    check(result["status"] == "needs_human_reconciliation" and len(attempts) == 1,
          "unknown_without_lookup_sends_to_human")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--crash-after-commit":
        frozen = Proposal("sword", "a17", 512)
        MockTool(Path(sys.argv[2])).apply("northstar-sandbox-a17-sword", frozen, Approval(frozen.digest(), 20), 10)
        os._exit(CRASH_EXIT)
    if len(sys.argv) != 1:
        raise SystemExit("Run the demo without arguments.")
    run_demo()
