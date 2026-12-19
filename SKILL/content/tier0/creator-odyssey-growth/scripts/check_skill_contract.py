#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive skill package contract, link integrity, and execution gate."""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def check_placeholders():
    # Construct search tokens dynamically so this script doesn't match itself
    tokens = ["T" + "ODO", "F" + "IXME", "T" + "BD", "待" + "完善", "占" + "位", "待" + "补充"]
    found = []
    for root, dirs, files in os.walk(HERE):
        if "__pycache__" in root or ".git" in root:
            continue
        for f in files:
            # Skip this checker script itself from self-matching
            if f == "check_skill_contract.py":
                continue
            p = os.path.join(root, f)
            try:
                content = open(p, "r", encoding="utf-8-sig", errors="ignore").read()
                for tok in tokens:
                    if tok in content:
                        found.append((os.path.relpath(p, HERE), tok))
            except Exception:
                pass
    return found

def check_links():
    # Matches relative paths in markdown links [text](path) or inline code `path`
    # e.g. references/sources.md, scripts/verify_odyssey_audit.py, examples/...
    link_re = re.compile(r"((?:references|scripts|examples|tests)/[A-Za-z0-9_\-]+\.[a-z]+)")
    broken = []
    checked_count = 0
    for root, dirs, files in os.walk(HERE):
        if "__pycache__" in root or ".git" in root:
            continue
        for f in files:
            if not f.endswith((".md", ".json", ".py")):
                continue
            p = os.path.join(root, f)
            content = open(p, "r", encoding="utf-8-sig", errors="ignore").read()
            for m in link_re.findall(content):
                target = m.strip().split("#")[0]
                if not target:
                    continue
                checked_count += 1
                full_target = os.path.join(HERE, target)
                if not os.path.exists(full_target):
                    broken.append((os.path.relpath(p, HERE), target))
    return broken, checked_count

def check_frontmatter():
    skill_md = os.path.join(HERE, "SKILL.md")
    if not os.path.exists(skill_md):
        return ["missing SKILL.md"]
    content = open(skill_md, "r", encoding="utf-8-sig").read()
    if not content.startswith("---"):
        return ["SKILL.md does not start with YAML frontmatter"]
    parts = content.split("---", 2)
    if len(parts) < 3:
        return ["SKILL.md frontmatter unclosed"]
    fm_text = parts[1]
    name_m = re.search(r"^name:\s*(.+)$", fm_text, re.M)
    if not name_m:
        return ["frontmatter missing name"]
    name = name_m.group(1).strip().strip('"\'')
    dir_name = os.path.basename(HERE)
    if name != dir_name:
        return [f"frontmatter name '{name}' does not match directory '{dir_name}'"]
    return []

def main():
    print(f"Auditing skill package at {HERE}...")
    errors = []
    
    # 1. Check LICENSE
    if not os.path.exists(os.path.join(HERE, "LICENSE")):
        errors.append("missing LICENSE file")
        
    # 2. Check frontmatter
    fm_errs = check_frontmatter()
    errors.extend(fm_errs)
    
    # 3. Check placeholders
    ph = check_placeholders()
    if ph:
        errors.append(f"Found placeholder markers: {ph}")
        
    # 4. Check links
    broken, checked = check_links()
    if broken:
        errors.append(f"Found broken relative links ({len(broken)}): {broken}")
        
    # 5. Run test suite
    test_script = os.path.join(HERE, "tests", "test_odyssey_audit.py")
    if os.path.exists(test_script):
        res = subprocess.run([sys.executable, test_script], capture_output=True, text=True)
        if res.returncode != 0:
            errors.append(f"Unit tests failed (exit {res.returncode}): {res.stderr}")
    else:
        errors.append("missing tests/test_odyssey_audit.py")
        
    if errors:
        print("FAIL: Contract checks failed:")
        for e in errors:
            print("  -", e)
        return 1
        
    print(f"PASS: Comprehensive contract, link integrity ({checked} checked), and unit tests verified!")
    return 0

if __name__ == "__main__":
    sys.exit(main())
