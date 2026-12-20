#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Minimal end-to-end walkthrough of the stigmergy ledger.

Runs the real CLI as subprocesses in a temporary directory. Exits 0 only if
the scripted outcomes match (including the expected rejections). Uses the
deterministic test clock (LEDGER_TEST_CLOCK=1) so lease timing is repeatable.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "scripts" / "ledger.py"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", LEDGER_TEST_CLOCK="1")

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def run(db: str, *args: str, expect: int = 0) -> str:
    cmd = [sys.executable, str(LEDGER), args[0], "--db", db, *args[1:]]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=ENV, timeout=60)
    label = " ".join(args[:2])
    if p.returncode != expect:
        print(f"[UNEXPECTED exit {p.returncode}, expected {expect}] {label}\n{p.stdout}{p.stderr}")
        raise SystemExit(1)
    out = (p.stdout or p.stderr).strip()
    print(f"$ ledger.py {label} ...  -> exit {p.returncode}")
    print("  " + out.replace("\n", "\n  ")[:360])
    return out


def main() -> int:
    tmp = tempfile.mkdtemp(prefix="stigmergy-walkthrough-")
    db = os.path.join(tmp, "ledger.sqlite")
    try:
        run(db, "init", "--total-budget", "20000", "--now", "1000")
        run(db, "add-task", "--id", "T1", "--title", "冻结接口契约", "--done-when",
            "contracts/payments.md 提交且三方确认", "--budget", "6000", "--now", "1000")
        run(db, "add-task", "--id", "T2", "--title", "实现支付回调", "--done-when",
            "pytest tests/payments 退出码 0，commit 写入 evidence", "--budget", "8000",
            "--depends-on", "T1", "--now", "1000")
        run(db, "claim", "--task", "T1", "--agent", "agent-a", "--lease", "300", "--now", "1001")
        run(db, "claim", "--task", "T1", "--agent", "agent-b", "--lease", "300", "--now", "1002", expect=3)
        run(db, "start", "--task", "T1", "--agent", "agent-a", "--now", "1003")
        run(db, "complete", "--task", "T1", "--agent", "agent-a", "--evidence",
            "commit:abc123; contracts/payments.md; reviewers: fe,be,qa", "--tokens-used", "1800", "--now", "1100")
        run(db, "claim", "--task", "T2", "--agent", "agent-b", "--lease", "300", "--now", "1101")
        run(db, "record-usage", "--task", "T2", "--agent", "agent-b", "--tokens", "2500", "--now", "1200")
        run(db, "add-memory", "--key", "payments.error-format", "--content",
            "支付错误统一返回 application/problem+json，且带 trace_id", "--source",
            "contracts/payments.md#errors", "--by", "agent-b", "--now", "1201")
        run(db, "verify-memory", "--key", "payments.error-format", "--by", "agent-b", "--now", "1202", expect=2)
        run(db, "verify-memory", "--key", "payments.error-format", "--by", "agent-a", "--now", "1203")
        run(db, "complete", "--task", "T2", "--agent", "agent-b", "--evidence",
            "commit:def456; pytest 18 passed", "--tokens-used", "4000", "--now", "1300")
        # budget gate flow: reject -> decide -> retry with --gate-ref
        run(db, "add-task", "--id", "T3", "--title", "补回归测试", "--done-when",
            "pytest tests/payments 退出码 0，日志写入 evidence", "--budget", "1000", "--now", "1400")
        run(db, "claim", "--task", "T3", "--agent", "agent-c", "--lease", "200", "--now", "1401")
        run(db, "record-usage", "--task", "T3", "--agent", "agent-c", "--tokens", "1200", "--now", "1402", expect=5)
        out = run(db, "decide", "--gate", "budget_overrun", "--task", "T3", "--by", "lead",
                  "--record", "ADR-7", "--extra-tokens", "500", "--now", "1403")
        m = re.search(r"#(\d+)", out)
        gate = m.group(1) if m else "1"
        run(db, "record-usage", "--task", "T3", "--agent", "agent-c", "--tokens", "1200",
            "--gate-ref", gate, "--now", "1404")
        run(db, "complete", "--task", "T3", "--agent", "agent-c", "--evidence",
            "commit:789abc; pytest 21 passed", "--now", "1405")
        run(db, "verify")
        out = run(db, "export", "--format", "json", "--now", "1406")
        data = json.loads(out)
        print(f"walkthrough ok: tasks={len(data['tasks'])} memories={len(data['memories'])} "
              f"gates={len(data['gate_decisions'])} events={len(data['events'])}")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
