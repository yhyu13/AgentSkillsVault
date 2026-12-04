# -*- coding: utf-8 -*-
"""Check the skill package has its required entry points and no broken refs."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
required = [
    "SKILL.md",
    "references/measured-run.md",
    "scripts/check_package.py",
    "scripts/fetch_bili.py",
    "scripts/transcribe_chunks.py",
    "scripts/tts_edge.py",
    "scripts/build_audio.py",
    "scripts/shot.mjs",
    "scripts/render_video.mjs",
    "scripts/render_pptx.py",
    "assets/sample-timeline.json",
]
missing = [item for item in required if not (ROOT / item).is_file()]
text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
refs = re.findall(r"`((?:references|scripts|assets)/[^`\s]+)`", text)
broken = [ref for ref in refs if not (ROOT / ref).exists()]
if missing or broken:
    for item in missing:
        print("MISSING", item)
    for item in broken:
        print("BROKEN", item)
    sys.exit(1)
print("OK files=%d refs=%d" % (len(required), len(set(refs))))
