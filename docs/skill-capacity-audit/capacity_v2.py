"""Observable instruction signals, rubric v2. No execution or quality inference.

A hit is a location for a reviewer to inspect, not proof that the advice is right.
The English/Chinese patterns deliberately describe relationships, not a vocabulary
test. Each check pays at most once across the whole reachable document graph.
"""
from __future__ import annotations

import hashlib
import json
import os
import posixpath
import re
import stat
import sys
from collections import deque
from pathlib import Path
from urllib.parse import unquote

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from check_manifest import SKIP_DIRS, is_nested_payload, is_template_dir  # noqa: E402
from skills_lock import NOISE_NAMES, canonical_file_bytes, is_noise  # noqa: E402
sys.path.pop(0)

# Keys also define the report order. Points are static coverage only.
CHECKS = {
    "name": ("A_contract", 1, "Entry name matches the package directory"),
    "description": ("A_contract", 1, "Description contains usable text"),
    "choice": ("B_guidance", .5, "A condition changes the action"),
    "alternative": ("B_guidance", .5, "An alternative or a test that changes the choice"),
    "recovery": ("B_guidance", .5, "Failure or uncertainty leads to a fallback or stop"),
    "boundary": ("B_guidance", .5, "An explicit limit on what to do or claim"),
    "input": ("C_workflow", 1, "An input or prerequisite to obtain"),
    "output": ("C_workflow", 1, "A concrete output or recorded result"),
    "trace": ("D_verification", 1, "A claim or check tied to observable evidence"),
    "acceptance": ("D_verification", 1, "An observable test or acceptance criterion"),
    "dependencies": ("E_integrity", 1, "Required local references resolve within the package"),
    "finished": ("E_integrity", 1, "Prose present and no unfinished instruction detected"),
}
DOC_LIMIT = 64
BYTE_LIMIT = 2 * 1024 * 1024
AT = r"(?:(?!\.\s)[^。！？!?\n;；]){0,88}?"
WHEN = r"(?:若|如果|当(?!作|成|前|然|地)|遇到|一旦|仅在|只有|在[^，。；\n]{1,30}时|\b(?:if|when|unless|whenever|only for)\b)"
ACT = (r"(?<!cannot )(?<!not )(?<!不要)(?<!禁止)(?<!不)(?:选择|改用|改为|改成|执行|先查|先按|采集|检查|切换|保留|转交|跳过|重试|重跑|拒绝|停止|撤销|回滚|退回|报告|返回|标记|标为|标注|注明|写明|输出|"
       r"\b(?:choose|use|switch|run|retry|return|skip|fall back|stop|ask|reject|abort|report|record|check|select|revert|roll back|keep|prefer|request|fail)\b)")
FAIL = (r"(?:缺失|缺少|失败|超时|报错|不通过|无法|不足|不能确认|不确定|没有|未获|为零|不存在|无效|不一致|"
        r"\b(?:missing|absent|fails?|failure|invalid|error|empty|timeout|unavailable|unknown|uncertain|cannot|can't|insufficient|not found|denied|inconclusive)\b)")
RECOVER = (r"(?<!cannot )(?<!not )(?<!不)(?:停止|拒绝|跳过|回滚|恢复|撤销|重试|重跑|重测|转交|退回|补齐|询问|请求|改用|保留|留待|降级|标明|标注|明确写|注明|标为|"
           r"\b(?:stop|halt|abort|escalate|decline|refuse|reject|ask|request|skip|retry|re-run|rerun|restore|roll back|revert|fall back|return|mark|report|exit)\b)")
OBJECT = (r"(?:[\u3400-\u9fff]{2}|(?:(?:the|an?|your|each|all|our)\s+)?"
          r"(?!(?:the|and|that|must|for|with|from|will|when|this|should)\b)[a-z0-9_./-]{3,})")
OBS = (r"(?:证据|依据|来源|原文|原始|日志|记录号|行号|样本|截图|计数器|指标|采样|数据|路径|文件|结果|耗时|引用|"
       r"\b(?:evidence|source|citation|baseline|measurements?|metrics?|logs?|traces?|screenshots?|paths?|files?|results?|samples?|line numbers?|artifacts?|counters?)\b)")
TEST = r"(?:检查|校验|核对|验证|确认|断言|对比|比较|测试|复测|验收|\b(?:verify|ensure|assert|check|compare|test|confirm|validate|expect|require)\b)"
EXPECT = (r"(?:是否|一致|相同|相等|符合|正数|大于|小于|低于|高于|至少|不少于|不超过|等于|改变|差异|通过|为空|非空|存在|为零|可复现|"
          r"[<>=≤≥]\s*[\w.-]|\b(?:match(?:es)?|same|differs?|equals?|exactly|exists?|contains?|absent|present|unchanged|non[- ]?empty|passes?|fails?|at least|at most|below|above|against|within)\b)")
RULES = {
    "choice": WHEN + AT + ACT,
    "alternative": (r"(?:否则|反之|另一种情况|\b(?:otherwise|instead|else(?=\s*[:,])|alternatively)\b)" + AT + ACT
                    + r"|(?:交换|改变|替换|反转|对调|推翻|\b(?:swap|reverse|vary|change|falsify)\b)" + AT
                    + r"(?:判断|选项|选择|结论|置信度|改判|\b(?:decision|choice|conclusion|recommendation|confidence)\b)"
                    + r"|" + ACT + AT + r"(?:而非|而不是|而不选|\brather than\b|\binstead of\b)" + AT + OBJECT),
    "recovery": FAIL + AT + RECOVER,
    "boundary": (r"(?:禁止|不得|切勿|不允许|不要|严禁|不可擅自|不执行|只能|仅允许|\b(?:do not|must not|never|only allow|don't|forbidden to)\b)"
                 + r"[\s:：]*" + OBJECT),
    "input": (r"(?:输入|前提|前置条件|先读取|先读|先确认|收集|获取|索取|要求提供|"
              r"\b(?:inputs?|prerequisites?|read|collect|obtain|gather|ask for|start with|request|load)\b)"
              r"[\s:：-]*(?!以及|和输出|和产物|and output\b)" + OBJECT),
    "output": (r"(?:交付|生成|输出|写出|写明|出具|保存|返回|记录|列出|导出|提供|建立|产物|"
               r"\b(?:outputs?|deliverables?|deliver|produce|generate|write|return|save|emit|record|export|list|report|provide)\b)"
               r"[\s:：-]*(?!以及|和输入|and input\b)" + OBJECT),
    "trace": (r"(?:定位|引用|指回|附上|指向|采集|记录|追溯|标注|对照|提取|提供|列出|核对|"
              r"\b(?:cite|attach|locate|trace|capture|reference|link|collect|measure|log|record|include|compare|provide|show)\b)"
              + AT + OBS),
    "acceptance": TEST + AT + EXPECT
                  + r"|(?:退出码?|状态码|返回码|\b(?:exit(?: code| status)?|status code)\b)\s*(?:应为|为|is|must be|[:=])?\s*\d+",
}
RULES = {key: re.compile(pattern, re.I) for key, pattern in RULES.items()}
UNFINISHED = re.compile(r"^(?:TODO|FIXME|TBD|XXX|WIP|coming soon|to be written|placeholder)\b|^(?:待补充|待完善|占位|未实现)", re.I)


def _redirected(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _fail(error):
    raise error


def discover(root):
    """Mirror the curated manifest, including its nested-skill exception."""
    for folder, dirs, files in os.walk(root, onerror=_fail):
        parent = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not is_template_dir(d)
                         and not _redirected(parent / d))
        if "SKILL.md" in files and not is_nested_payload(parent.relative_to(root).as_posix()):
            yield parent


def snapshot(root, *, exact_bytes=False):
    """Lock-compatible fingerprint and local path index. Never follow internal links.

    Read the bytes that will be scored, rather than looking up a potentially stale
    lock entry. No silent omissions of unreadable files. Bound retained text.
    Use exact_bytes for trial identity only, never for the portable lock.
    """
    entries, available, docs = [], set(), {}
    for folder, dirs, files in os.walk(root, onerror=_fail):
        dirs[:] = sorted(d for d in dirs if d not in NOISE_NAMES)
        for name in dirs + sorted(files):
            path = Path(folder) / name
            rel = path.relative_to(root).as_posix()
            if is_noise(rel):
                continue
            if _redirected(path):
                raise ValueError(f"{root.name}: redirected package member {rel}")
            available.add(rel)
            if name in dirs:
                continue
            if not path.is_file():
                raise ValueError(f"{root.name}: not a regular file: {rel}")
            data = path.read_bytes()
            if not exact_bytes:
                data = canonical_file_bytes(data)
            digest = hashlib.sha256(data).hexdigest().upper()
            entries.append((rel, len(data), digest))
            if rel.lower().endswith((".md", ".markdown")):
                docs[rel] = (len(data), digest)
    manifest = "".join(f"{rel}|{size}|{sha}\n" for rel, size, sha in sorted(entries))
    fingerprint = hashlib.sha256(manifest.encode()).hexdigest()
    return fingerprint, available, docs, len(entries)


def read_document(root, doc, docs):
    data = canonical_file_bytes((root / doc).read_bytes())
    if hashlib.sha256(data).hexdigest().upper() != docs[doc][1]:
        raise ValueError(f"{root.name}: {doc} changed while scoring")
    return data.decode("utf-8-sig")


def visible_lines(text):
    """Exclude comments and fenced examples, preserving original line numbers."""
    fence, comment = "", False
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            if re.fullmatch(r"\s*" + re.escape(fence[0]) + "{%d,}" % len(fence) + r"\s*", line):
                fence = ""
            continue
        match = re.match(r"^\s*(`{3,}|~{3,})", line)
        if match and not comment:
            fence = match.group(1)
            continue
        clean = ""
        while line:
            if comment:
                _, end, line = line.partition("-->")
                comment = not end
            else:
                chunk, start, line = line.partition("<!--")
                clean += chunk
                comment = bool(start)
        yield number, clean.strip()


def prose_lines(lines):
    for number, line in lines:
        if not line or line.startswith(("#", ">", "|")):
            continue
        line = re.sub(r"^\s*(?:[-+*]\s+|\d+[.)、]\s*)", "", line)
        line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)
        line = line.replace("**", "").replace("`", "").strip()
        if line:
            yield number, line


def analyze(root, parse_frontmatter, collect_refs, allow_ref):
    """Apply v2 once per skill. Discover links only through package-local docs."""
    fingerprint, available, documents, file_count = snapshot(root)
    if "SKILL.md" not in documents or documents["SKILL.md"][0] > BYTE_LIMIT:
        raise ValueError(f"{root.name}: missing or oversized SKILL.md")
    raw = read_document(root, "SKILL.md", documents)
    fm, body = parse_frontmatter(raw)
    hits = {}

    def field(key):
        line = re.search("^" + key + r":", raw, re.M)
        return "SKILL.md:%d" % (1 + raw.count("\n", 0, line.start()))

    if fm.get("name") == root.name:
        hits["name"] = field("name")
    desc = fm.get("description", "").lstrip("|>+- ").strip()
    if re.search(r"[^\W\d_]", desc) and not UNFINISHED.search(desc) and len(set(desc.casefold())) > 1:
        hits["description"] = field("description")

    queue = deque(["SKILL.md"])
    seen, links, broken, skipped = set(), set(), set(), set()
    prose, unfinished, used = False, [], 0
    missing_at, exempt = set(), set()
    while queue:
        doc = queue.popleft()
        if doc in seen:
            continue
        seen.add(doc)
        size = documents[doc][0]
        if len(seen) > DOC_LIMIT or used + size > BYTE_LIMIT:
            skipped.add(doc)
            continue
        used += size
        if doc == "SKILL.md":
            content = "\n" * (raw.count("\n") - body.count("\n")) + body
        else:
            content = read_document(root, doc, documents)
        lines = list(visible_lines(content))
        # Markdown inside inline code illustrates syntax, not dependencies.
        visible = "\n".join(line for _, line in lines)
        visible = re.sub(r"`[^`\n]*`", lambda m: " " if "](" in m[0] else m[0], visible)
        # Existing root extraction includes bare references/ and scripts/ paths.
        # In attachments only actual Markdown links are dependencies. A table
        # describing files the user should CREATE must not count as missing input.
        refs = collect_refs(visible) if doc == "SKILL.md" else {
            t.split("#")[0] for t in re.findall(r"\]\(<?([^\s)>]+)", visible)
            if not re.match(r"^(?:[a-z]+:|[/#~$])", t, re.I)}
        for ref in sorted(refs):
            target = posixpath.normpath(posixpath.join(posixpath.dirname(doc), unquote(ref).replace("\\", "/")))
            links.add(target)
            if target not in available:
                # A project-output exemption for the entry must not silently
                # pardon a real dependency in another document.
                origin = next((n for n, line in lines if ref in line), "?")
                detail = f"{doc}:{origin} -> {target}"
                allowed = (allow_ref(target) or allow_ref(ref) if doc == "SKILL.md"
                           else allow_ref(f"{doc} -> {target}"))
                if allowed:
                    exempt.add(detail)
                else:
                    broken.add(target)
                    missing_at.add(detail)
            elif target in documents and target not in seen:
                queue.append(target)
        for line_no, line in prose_lines(lines):
            where = f"{doc}:{line_no}"
            if UNFINISHED.search(line):
                unfinished.append(where)
                continue
            # Avoid standalone headings, noise and bare lists of rubric terms.
            if not re.search(r"[^\W\d_]", line) or len(set(line.casefold())) < 4:
                continue
            prose = True
            for key, pattern in RULES.items():
                if key in hits:
                    continue
                for match in pattern.finditer(line):
                    # A failed prerequisite followed by "stop" is recovery.
                    # Don't pay for the same response again as a normal choice.
                    if key == "choice" and RULES["recovery"].search(match[0]):
                        continue
                    hits[key] = where
                    break

    if not broken and not skipped:
        hits["dependencies"] = f"{len(links)} local targets checked"
    if prose and not unfinished and not skipped:
        hits["finished"] = f"{len(seen)} documents checked"
    points = dict.fromkeys((group for group, _, _ in CHECKS.values()), 0.)
    for key in hits:
        group, value, _ = CHECKS[key]
        points[group] += value
    return {
        "skill": root.name, "path": str(root), "rubric": "v2", "score": sum(points.values()), **points,
        "package_sha256": fingerprint, "file_count": file_count,
        "frontmatter": bool(fm), "name_matches_dir": "name" in hits,
        "desc_chars": len(desc), "body_chars": len(body), "documents_checked": len(seen - skipped),
        "skipped_documents": "; ".join(sorted(skipped)), "refs_checked": len(links),
        "broken_refs": len(broken), "broken_list": "; ".join(sorted(broken)),
        "unresolved_at": "; ".join(sorted(missing_at)), "exempt_refs": "; ".join(sorted(exempt)),
        "placeholder_markers": bool(unfinished), "unfinished_at": "; ".join(unfinished[:6]),
        "signals": json.dumps(hits, ensure_ascii=False, sort_keys=True), "not_detected": ", ".join(k for k in CHECKS if k not in hits),
        "body_hash": hashlib.sha256(" ".join(body.lower().split()).encode()).hexdigest(),
    }
