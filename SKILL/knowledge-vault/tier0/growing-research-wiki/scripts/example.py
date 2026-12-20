#!/usr/bin/env python3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def main():
    with tempfile.TemporaryDirectory(prefix="growing-wiki-example-") as temp:
        wiki = Path(temp) / "wiki"
        for command in (
            [sys.executable, str(ROOT / "init_wiki.py"), "--root", str(wiki), "--domain", "example research"],
            [sys.executable, str(ROOT / "inventory_sources.py"), "--root", str(wiki)],
            [sys.executable, str(ROOT / "audit_wiki.py"), "--root", str(wiki)],
        ):
            result = subprocess.run(command, text=True, capture_output=True, encoding="utf-8")
            print(result.stdout.strip())
            if result.returncode != 0:
                return result.returncode
    return 0

if __name__ == "__main__":
    sys.exit(main())
