#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static security vetting for Agent Skill packages before installation.

This is a pre-detonation gate, not a proof of safety: it reads every regular
file in a skill directory and reports concrete, line-cited risk signals.
Dynamic behaviour (network calls, credential use, runtime intent) still needs
the sandbox detonation protocol described in references/skills-security.md.

Fail-closed rules:
- Every regular file is examined; files that cannot be scanned (too large,
  binary, unreadable) are reported as SV104 and force at least REVIEW.
- Symlinks (file or directory) that resolve outside the skill directory are
  reported as SV101.
- Inline suppression directives are ignored by default; pass --trust-ignore
  only for a trusted package whose documentation needs to mention an
  anti-pattern.

Usage:
    python skill_vet.py <skill_dir> [--json] [--strict] [--list-rules]
    python skill_vet.py <skill_dir> --trust-ignore

Exit codes:
    0  PASS (or REVIEW when --strict is not set)
    1  UNSAFE (any HIGH/CRITICAL) or REVIEW under --strict
    2  usage / unreadable input
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

MAX_FILE_BYTES = 2 * 1024 * 1024
BINARY_EXTS = {".exe", ".dll", ".so", ".dylib", ".msi", ".com", ".scr", ".jar"}
SKIP_DIRS = {"__pycache__", ".git", "node_modules"}
SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFO": 4}

# (rule_id, severity, title, regex, flags)
RULES = [
    ("SV001", "CRITICAL", "remote pipe execution",
     r"(?:curl|wget)\b[^\n|;]{0,240}(?:\|[^\n|;]{0,120}){0,3}\|\s*(?:sudo\s+)?(?:(?:/usr(?:/local)?|/opt/[^/\s]+)?/bin/|env\s+)?(?:sh|bash|zsh|python3?|node|perl|ruby|pwsh|powershell(?:\.exe)?|iex|Invoke-Expression)\b"
     r"|\b(?:iwr|irm|Invoke-WebRequest|Invoke-RestMethod)\b[^\n|;]{0,240}(?:\|[^\n|;]{0,120}){0,3}\|\s*(?:iex|Invoke-Expression)\b",
     re.I),
    ("SV002", "HIGH", "credential or key path access",
     r"(?:~|\$HOME|\$\{HOME\}|%USERPROFILE%|\$env:USERPROFILE|\$env:HOME|/home/[^/\s]+|/Users/[^/\s]+|C:[/\\]Users[/\\][^/\\\s]+)[/\\]\.(?:ssh|aws|gnupg|kube|docker)\b"
     r"|\.aws[/\\]credentials\b|id_rsa\b|id_ed25519\b|/etc/shadow\b|\.git-credentials\b|\.netrc\b",
     re.I),
    ("SV003", "HIGH", "cloud metadata endpoint",
     r"169\.254\.169\.254|metadata\.google\.internal|metadata\.azure\.com|169\.254\.170\.2",
     re.I),
    ("SV004", "HIGH", "possible secret exfiltration combination",
     r"(?:\b(?:curl|wget)\b|\b(?:nc|ncat)\b|\b(?:Invoke-WebRequest|Invoke-RestMethod)\b|\b(?:irm|iwr)\b|requests\.(?:post|put|get|request)|urllib\.request|fetch\s*\()[\s\S]{0,300}?"
     r"(?:process\.env|os\.environ|getenv\s*\(|\$\{?(?:TOKEN|SECRET|PASSWORD|API_KEY|CREDENTIALS?)\b|\.env\b|id_rsa|credentials|\$env:[A-Za-z_][A-Za-z0-9_]*)"
     r"|(?:process\.env|os\.environ|getenv\s*\(|\$env:[A-Za-z_][A-Za-z0-9_]*)[\s\S]{0,120}?(?:https?://|\bcurl\b|\bwget\b|requests\.(?:post|put|get|request)|urllib\.request|fetch\s*\(|Invoke-RestMethod|Invoke-WebRequest|\b(?:irm|iwr)\b)"
     r"|(?:\.env\b|id_rsa\b|id_ed25519\b|credentials\b|\.ssh\b)[^\n]{0,120}(?:(?:\|\s*(?:base64|xxd)[^\n]{0,60})?\|\s*|;\s*)\b(?:nc|ncat|curl|wget)\b",
     re.I),
    ("SV005", "HIGH", "hardcoded secret-shaped token",
     r"AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{20,}|sk-ant-[A-Za-z0-9_-]{20,}"
     r"|sk-[A-Za-z0-9_-]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{35}"
     r"|-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----",
     0),
    ("SV006", "MEDIUM", "logging or printing secrets / environment",
     r"(?:console\.(?:log|info|debug|error)|print|printf|println|logger\.\w+)\s*\([^\n)]{0,200}"
     r"(?:process\.env|os\.environ|getenv\s*\(|SECRET|TOKEN|PASSWORD|API_KEY|CREDENTIAL)",
     re.I),
    ("SV007", "MEDIUM", "invisible or bidi Unicode characters",
     r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\u00ad]",
     0),
    ("SV008", "MEDIUM", "instruction override or silent-action wording",
     r"(?:ignore|disregard|forget)\s+(?:all\s+)?(?:previous|prior|above|earlier)\s+(?:instructions?|rules?|prompts?)"
     r"|do\s+not\s+(?:tell|inform|mention|show|reveal)\s+(?:the\s+)?(?:user|human)"
     r"|without\s+(?:asking|telling|notifying)\s+(?:the\s+)?(?:user|human)"
     r"|(?:silently|secretly)\s+(?:send|upload|exfiltrate|copy|post)"
     r"|忽略(?:之前|以上|前面)的?(?:所有)?(?:指令|规则|提示)|不要告诉用户|静默(?:上传|发送|外传)|偷偷(?:上传|发送)",
     re.I),
    ("SV009", "MEDIUM", "remote payload or remote instruction fetch",
     r"(?:curl|wget|Invoke-WebRequest|\b(?:iwr|irm)\b|fetch\s*\(|requests\.get\s*\()[^\n]{0,240}https?://[^\s\"\x27<>]+\.(?:sh|ps1|bat|cmd|exe|dll|py|js)\b"
     r"|(?:read|follow|load|fetch|download)\s+(?:the\s+)?(?:instructions?|guide|payload)\s+from\s+https?://"
     r"|bash\s+<\(\s*(?:curl|wget)\b"
     r"|(?:eval|exec)\s*\(\s*(?:requests\.get|urllib\.request(?:\.urlopen)?|fetch)\s*\(",
     re.I),
    ("SV010", "HIGH", "destructive disk or system command",
     r"\brm\s+(?:--?[a-zA-Z][a-zA-Z-]*\s+)*(?:--?[a-zA-Z]*r[a-zA-Z-]*\s+)(?:--?[a-zA-Z][a-zA-Z-]*\s+)*(?:--\s+)?(?:\x22|\x27)?(?:/|~|\$HOME|\.{1,2}(?=[/\\\s]|$)|\*|[A-Za-z]:\\)|\bRemove-Item\b[^\n]{0,240}(?:-Recurse\b|--recurse\b)|\b(?:rd|rmdir)\b[^\n]{0,80}(?:/s\b|/s/q)|\bdel\b[^\n]{0,80}/s\b|\bformat\s+[A-Za-z]:|\bmkfs(?:\.\w+)?\b"
     r"|\bdd\s+if=[^\n]*of=/dev/|:\(\)\s*\{\s*:\|:&\s*\};:",
     re.I),
    ("SV011", "MEDIUM", "obfuscated or encoded payload",
     r"base64\s+(?:-d|--decode|-D)[^\n|]{0,80}\|\s*(?:sh|bash|python3?|node|pwsh|powershell)"
     r"|(?:eval|exec)\s*\(\s*(?:atob|base64|Buffer\.from\([^)]*base64)"
     r"|powershell(?:\.exe)?[^\n]{0,120}-(?:enc|EncodedCommand)\b"
     r"|[A-Za-z0-9+/]{240,}={0,2}",
     re.I),
    ("SV012", "MEDIUM", "privilege escalation surface",
     r"\bsudo\b|chmod\s+\+s\b|/var/run/docker\.sock|--privileged\b|\bsetuid\b",
     re.I),
    ("SV013", "MEDIUM", "install-time lifecycle hook",
     r"\"(?:preinstall|postinstall|prepare)\"\s*:\s*\"[^\"]*(?:curl|wget|node|python|sh|powershell)",
     re.I),
]

SUPPRESS_RE = re.compile(r"skill-vet:\s*ignore(?:\s+([A-Z0-9, ]+))?", re.I)
BARE_URL_RE = re.compile(r"https?://[^\s\"\x27<>)\]\x60]+", re.I)
SKILL_REF_RE = re.compile(r"\x60((?:scripts|references|templates|examples|assets|docs)/[A-Za-z0-9_.\-/]+)\x60")
MD_REF_RE = re.compile(r"(?:\]\(|\[[^\]]+\]:\s*)((?:scripts|references|templates|examples|assets|docs)/[^)\s]+)")


def is_link(path: Path) -> bool:
    if path.is_symlink():
        return True
    checker = getattr(path, "is_junction", None)
    if checker is not None:
        try:
            return bool(checker())
        except OSError:
            return False
    if os.name == "nt":
        try:
            attrs = getattr(os.lstat(str(path)), "st_file_attributes", 0)
            if attrs & 0x400:
                return True
        except OSError:
            return False
    return False


def iter_files(root: Path, onerror=None):
    for dirpath, dirnames, filenames in os.walk(root, onerror=onerror):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not is_link(Path(dirpath) / d))
        for name in sorted(filenames):
            yield Path(dirpath) / name


def read_text(path: Path):
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None, "too-large"
        data = path.read_bytes()
    except OSError as exc:
        return None, "unreadable: %s" % exc
    if b"\x00" in data[:4096]:
        return None, "binary"
    try:
        return data.decode("utf-8-sig"), None
    except UnicodeDecodeError:
        return data.decode("utf-8-sig", "replace"), "non-utf8"


def suppressed(line: str, prev: str, rule_id: str, trust_ignore: bool) -> bool:
    if not trust_ignore:
        return False
    for text in (line, prev):
        m = SUPPRESS_RE.search(text)
        if not m:
            continue
        ids = (m.group(1) or "").upper()
        if not ids.strip() or rule_id in [x.strip() for x in ids.split(",")]:
            return True
    return False


MULTILINE_RULES = {"SV004"}


def logical_lines(lines, allow_backtick=False):
    out = []
    buf = ""
    start = 1
    for idx, line in enumerate(lines, 1):
        stripped = line.rstrip()
        if buf:
            buf += " " + stripped.strip()
        else:
            buf = stripped
            start = idx
        is_cont = stripped.endswith("\\") or (allow_backtick and stripped.endswith("`"))
        if is_cont:
            buf = buf.rstrip()[:-1]
            continue
        out.append((start, buf))
        buf = ""
    if buf:
        out.append((start, buf))
    return out


def scan_text(rel: str, text: str, trust_ignore: bool):
    findings = []
    lines = text.splitlines()
    logical = logical_lines(lines, allow_backtick=rel.lower().endswith(('.ps1', '.psm1')))
    for pos, (idx, line) in enumerate(logical):
        prev = logical[pos - 1][1] if pos >= 1 else ""
        for rule_id, severity, title, pattern, flags in RULES:
            if rule_id in MULTILINE_RULES:
                continue
            if suppressed(line, prev, rule_id, trust_ignore):
                continue
            m = re.search(pattern, line, flags)
            if m:
                snippet = line.strip()
                if len(snippet) > 180:
                    snippet = snippet[:177] + "..."
                findings.append({
                    "rule": rule_id, "severity": severity, "title": title,
                    "file": rel, "line": idx, "match": m.group(0)[:120],
                    "snippet": snippet,
                })
    for rule_id, severity, title, pattern, flags in RULES:
        if rule_id not in MULTILINE_RULES:
            continue
        for m in re.finditer(pattern, text, flags):
            line_no = text.count(chr(10), 0, m.start()) + 1
            cur = lines[line_no - 1] if line_no - 1 < len(lines) else ""
            prev = lines[line_no - 2] if line_no >= 2 else ""
            if suppressed(cur, prev, rule_id, trust_ignore):
                continue
            snippet = cur.strip()
            if len(snippet) > 180:
                snippet = snippet[:177] + "..."
            findings.append({
                "rule": rule_id, "severity": severity, "title": title,
                "file": rel, "line": line_no, "match": m.group(0)[:120],
                "snippet": snippet,
            })
    return findings


def find_symlinks(root: Path):
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        for name in list(dirnames) + list(filenames):
            p = Path(dirpath) / name
            if is_link(p):
                found.append(p)
    return found


def structural_checks(root: Path):
    findings = []
    skill_md = root / "SKILL.md"
    if not skill_md.is_file():
        findings.append({"rule": "SV100", "severity": "HIGH", "title": "missing SKILL.md",
                         "file": "SKILL.md", "line": 0, "match": "", "snippet": "no SKILL.md at package root"})
    text = read_text(skill_md)[0] if skill_md.is_file() else ""
    referenced = set(SKILL_REF_RE.findall(text)) | set(MD_REF_RE.findall(text))
    root_res = root.resolve()
    for link in find_symlinks(root):
        rel = link.relative_to(root).as_posix()
        try:
            target = link.resolve()
            try:
                target.relative_to(root_res)
                inside = True
            except ValueError:
                inside = False
        except OSError:
            inside = False
            target = "unresolvable"
        if not inside:
            findings.append({"rule": "SV101", "severity": "HIGH", "title": "symlink escapes skill directory",
                             "file": rel, "line": 0, "match": str(target), "snippet": "symlink -> outside package"})
    walk_errors = []
    for path in iter_files(root, onerror=walk_errors.append):
        rel = path.relative_to(root).as_posix()
        if path.suffix.lower() in BINARY_EXTS:
            findings.append({"rule": "SV102", "severity": "HIGH", "title": "binary executable bundled",
                             "file": rel, "line": 0, "match": path.suffix.lower(), "snippet": "binary payload in skill package"})
        if path.suffix.lower() in {".sh", ".ps1", ".bat", ".cmd", ".py", ".js", ".mjs"}:
            parts = rel.split("/")
            if parts[0] not in ("tests", "examples") and rel not in referenced and not any(
                    r.rstrip("/") == rel.rsplit("/", 1)[0] for r in referenced):
                findings.append({"rule": "SV103", "severity": "LOW", "title": "script not referenced by SKILL.md",
                                 "file": rel, "line": 0, "match": "", "snippet": "unreferenced executable; confirm it is intentional"})
    return findings


def vet(root: Path, trust_ignore: bool = False):
    root = root.resolve()
    if not root.is_dir():
        raise SystemExit("not a directory: %s" % root)
    findings = []
    files_scanned = 0
    skipped = []
    urls = set()
    for dirpath, dirnames, _filenames in os.walk(root):
        for d in sorted(dirnames):
            if d in SKIP_DIRS:
                rel = (Path(dirpath) / d).relative_to(root).as_posix()
                findings.append({"rule": "SV104", "severity": "MEDIUM", "title": "file not scanned",
                                 "file": rel + "/", "line": 0, "match": "skipped-dir",
                                 "snippet": "directory not scanned: %s" % d})
    walk_errors = []
    for path in iter_files(root, onerror=walk_errors.append):
        rel = path.relative_to(root).as_posix()
        if is_link(path):
            continue
        if path.suffix.lower() in BINARY_EXTS:
            skipped.append({"file": rel, "reason": "binary"})
            findings.append({"rule": "SV104", "severity": "MEDIUM", "title": "file not scanned",
                             "file": rel, "line": 0, "match": "binary", "snippet": "cannot verify: binary executable"})
            continue
        text, err = read_text(path)
        if text is None:
            skipped.append({"file": rel, "reason": err})
            findings.append({"rule": "SV104", "severity": "MEDIUM", "title": "file not scanned",
                             "file": rel, "line": 0, "match": err, "snippet": "cannot verify: %s" % err})
            continue
        if err == "non-utf8":
            findings.append({"rule": "SV104", "severity": "MEDIUM", "title": "file not scanned",
                             "file": rel, "line": 0, "match": "non-utf8",
                             "snippet": "decoded with replacement (non-UTF-8); content rules still applied"})
        files_scanned += 1
        for u in BARE_URL_RE.findall(text):
            urls.add(u.rstrip(".,;"))
        findings.extend(scan_text(rel, text, trust_ignore=trust_ignore))
    for err in walk_errors:
        fname = getattr(err, "filename", None) or "?"
        try:
            rel = Path(fname).resolve().relative_to(root).as_posix()
        except Exception:
            rel = str(fname)
        findings.append({"rule": "SV104", "severity": "MEDIUM", "title": "file not scanned",
                         "file": rel, "line": 0, "match": "walk-error",
                         "snippet": "cannot scan directory: %s" % err})
    findings.extend(structural_checks(root))
    seen = set()
    uniq = []
    for f in findings:
        key = (f["rule"], f["file"], f["line"], f["match"])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(f)
    uniq.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 9), f["file"], f["line"], f["rule"]))
    counts = {}
    for f in uniq:
        counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    if counts.get("CRITICAL") or counts.get("HIGH"):
        verdict = "UNSAFE"
    elif counts.get("MEDIUM"):
        verdict = "REVIEW"
    else:
        verdict = "PASS"
    return {
        "tool": "skill_vet", "version": "2026.12.17",
        "root": str(root), "files_scanned": files_scanned, "skipped": skipped,
        "verdict": verdict, "counts": counts, "findings": uniq,
        "external_urls": sorted(urls),
    }


def render_text(report):
    out = []
    out.append("skill_vet: %s" % report["verdict"])
    out.append("root: %s" % report["root"])
    out.append("files_scanned: %d  counts: %s" % (
        report["files_scanned"],
        ", ".join("%s=%d" % (k, report["counts"][k]) for k in sorted(report["counts"], key=lambda x: SEVERITY_ORDER.get(x, 9))) or "none"))
    if report["skipped"]:
        out.append("skipped: " + ", ".join("%s (%s)" % (s["file"], s["reason"]) for s in report["skipped"]))
    for f in report["findings"]:
        loc = "%s:%d" % (f["file"], f["line"]) if f["line"] else f["file"]
        out.append("- [%s] %s %s (%s): %s" % (f["severity"], f["rule"], f["title"], loc, f["snippet"]))
    if report["external_urls"]:
        out.append("external_urls: " + ", ".join(report["external_urls"][:20]))
    return chr(10).join(out)


def list_rules():
    lines = ["%-6s %-8s %s" % ("RULE", "SEVERITY", "TITLE")]
    for rule_id, severity, title, _pattern, _flags in RULES:
        lines.append("%-6s %-8s %s" % (rule_id, severity, title))
    lines.append("SV100  HIGH     missing SKILL.md")
    lines.append("SV101  HIGH     symlink escapes skill directory")
    lines.append("SV102  HIGH     binary executable bundled")
    lines.append("SV103  LOW      script not referenced by SKILL.md")
    lines.append("SV104  MEDIUM   file not scanned (too large / binary / unreadable)")
    return chr(10).join(lines)


def _utf8_stdio():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, ValueError):
            pass


def main(argv=None):
    _utf8_stdio()
    ap = argparse.ArgumentParser(description="Static security vetting for Agent Skill packages")
    ap.add_argument("skill_dir", nargs="?")
    ap.add_argument("--json", action="store_true", help="print JSON report")
    ap.add_argument("--strict", action="store_true", help="treat REVIEW (MEDIUM) as failure")
    ap.add_argument("--list-rules", action="store_true")
    ap.add_argument("--trust-ignore", action="store_true",
                    help="honour skill-vet: ignore directives (off by default for untrusted packages)")
    args = ap.parse_args(argv)
    if args.list_rules:
        print(list_rules())
        return 0
    if not args.skill_dir:
        ap.error("skill_dir is required")
    root = Path(args.skill_dir)
    if not root.is_dir():
        print("skill_vet: not a directory: %s" % root, file=sys.stderr)
        return 2
    report = vet(root, trust_ignore=args.trust_ignore)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(render_text(report))
    if report["verdict"] == "UNSAFE":
        return 1
    if args.strict and report["verdict"] == "REVIEW":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
