# -*- coding: utf-8 -*-
"""Gate the external-evidence file before it backs any slide or sentence.

    python check_evidence.py evidence/facts.json source/source.meta.json \\
                              source/transcript/transcript_clean.txt
    python check_evidence.py --selftest

Why this file exists
  A 57-second promo says a product exists and lists what it claims. Almost every
  figure a deck wants to show (stars, licence, release platforms) is not in the
  transcript. The narration gate compares numbers against the transcript only,
  so a short-video deck has two options: invent the figure, or drop it. This
  checker adds the third one — declare the figure, anchor it to a line of a
  file that is actually on disk (or a timestamp that actually says it), and let
  the same number gates accept it from there.

What is verified, per fact
  lines    the anchored line range of evidence/<file> exists, the recorded
           commit equals repo.commit, and `contains` (or every entry of
           `contains_all`) appears inside that range.
  json     the JSON pointer resolves and equals `equals`.
  video    the timecode lies inside the source duration, and at least one
           `keywords` entry appears in the transcript lines overlapping the
           window (a two-second buffer, because ASR stamps lines coarsely).
  numbers  every declared number must be *derived from that anchor*:
             - appears literally in the anchored text, or
             - appears in the JSON value, or
             - is the length of `count_of`, where each listed item itself
               appears in the anchored text.
           For a video fact the only text is the transcript window, so its
           numbers must appear there. There is no exemption: `count_of` does
           not license the other numbers on the same fact, and a video anchor
           licenses only what the window says. Both holes were found by review
           and are covered by the selftest.

The whitelist a downstream gate may use is the return value of `verify()`, never
a re-scan of the JSON: a fact that failed its anchor contributes nothing. That
is what makes `--evidence` mean "already verified" instead of "declared".

Failure classes are printed per fact id. Exit 1 on any failure, 0 when all
anchors hold, 2 on wrong usage.

Known limit, stated instead of hidden: a `lines` anchor proves the string is on
that line of the retrieved file. It does not prove the upstream file still says
so today — the recorded commit is what makes it re-checkable, not permanent.
"""
import argparse
import json
import os
import re
import sys
import tempfile

CJK = re.compile(r"[\u3400-\u9fff]")
STAMP = re.compile(r"\[(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\]")
NL = chr(10)
NUM = re.compile(r"\d+(?:\.\d+)?")
SCALE = {"万": 10000.0, "千": 1000.0, "亿": 100000000.0}
FOLD = re.compile(r"(?<=\d)[,，](?=\d{3}(?!\d))")
STAMP_ANY = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?")


def token_value(token):
    """'5万' -> 50000, '5' -> 5, both as int x100 like the other gates."""
    for unit, scale in SCALE.items():
        if token.endswith(unit):
            return int(round(float(token[:-len(unit)]) * scale * 100))
    return int(round(float(token) * 100))


def num_values(text):
    """Values a reader would say, units included.

    Comparing raw tokens let '5万' (50000) and '5' (5) sit in different units, so
    the evidence layer could not carry a figure with 万/千/亿 at all — the deck
    and narration gates folded the unit while this one did not (review round 6).
    """
    folded = STAMP_ANY.sub(" ", FOLD.sub("", str(text)))
    out = set()
    for m in NUM.finditer(folded):
        token = m.group()
        rest = folded[m.end():m.end() + 2]
        unit = rest.strip()[:1]
        out.add(token_value(token + unit if unit in SCALE else token))
    return out


def num_tokens(text):
    """Numbers a reader would see, as exact token strings.

    Substring matching was a real hole: anchored "9982" licensed a declared
    "99", and a video window's own timecode licensed "6". Compare tokens as
    tokens, and strip timecodes before looking. Thousands separators are folded
    first: "1,000" used to read as 1 and 000, which put a free 0 and 1 in the
    whitelist (review finding, round 4).
    """
    return set(NUM.findall(STAMP_ANY.sub(" ", FOLD.sub("", str(text)))))


def declared_tokens(raw):
    """Number tokens as written, with thousands separators folded."""
    folded = FOLD.sub("", str(raw))
    out = []
    for m in NUM.finditer(folded):
        rest = folded[m.end():m.end() + 2]
        unit = rest.strip()[:1]
        out.append(m.group() + unit if unit in SCALE else m.group())
    return out


def same_number(token, values):
    return token_value(token) in values


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def resolve_pointer(doc, pointer):
    cur = doc
    for part in str(pointer).split("."):
        if part == "":
            continue
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict):
            if part not in cur:
                raise KeyError(part)
            cur = cur[part]
        else:
            raise KeyError(part)
    return cur


def anchor_text(fact, base):
    """The literal text a fact is allowed to cite, or an error string."""
    kind = fact.get("kind")
    if kind == "json":
        rel = fact.get("file") or ""
        if not rel:
            return None, "json 事实缺 file 字段"
        path = os.path.join(base, rel)
        if not os.path.isfile(path):
            return None, "json 文件不存在 %s" % rel
        try:
            value = resolve_pointer(read_json(path), fact.get("pointer", ""))
        except Exception as exc:
            return None, "pointer %s 解析失败: %s" % (fact.get("pointer"), exc)
        return value, None
    if kind == "lines":
        rel = fact.get("file") or ""
        if not rel:
            return None, "lines 事实缺 file（应由 sources 提供）"
        path = os.path.join(base, rel)
        if not os.path.isfile(path):
            return None, "证据文件不存在 %s" % rel
        lines = open(path, encoding="utf-8").read().splitlines()
        lo, hi = (fact.get("lines") or [0, 0])[:2]
        if not (1 <= lo <= hi <= len(lines)):
            return None, "行号 %s..%s 超出文件（%d 行）" % (lo, hi, len(lines))
        return "\n".join(lines[lo - 1:hi]), None
    if kind == "video":
        return "", None          # the transcript window is checked by the caller
    return None, "未知 kind %r（允许 lines / json / video）" % kind


def video_window(fact):
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?:\s*-\s*(\d{1,2}):(\d{2}))?",
                     str(fact.get("t", "")).strip())
    if not m:
        return None
    a = int(m.group(1)) * 60 + int(m.group(2))
    b = int(m.group(3)) * 60 + int(m.group(4)) if m.group(3) else a + 8
    return a, b


def transcript_lines(transcript):
    out = []
    for line in transcript.splitlines():
        m = STAMP.search(line)
        if not m:
            continue
        a = int(m.group(1)) * 60 + int(m.group(2))
        b = int(m.group(3)) * 60 + int(m.group(4))
        out.append((a, b, line))
    return out


def scaled(tokens):
    """int × 100, the same unit check_narration.numbers_in() compares in."""
    out = set()
    for token in declared_tokens(tokens):
        out.add(token_value(token))
    return out


def verify(spec, duration=0.0, transcript=""):
    """Return (problems, numbers). numbers is what a gate may treat as backed."""
    base = spec.get("_base", ".")
    bad = []
    numbers = set()
    repo = spec.get("repo") or {}
    commit = str(repo.get("commit") or "")
    if len(commit) < 7:
        bad.append("repo.commit 缺失或过短：换源之后证据就无法复现")
    if not repo.get("retrieved"):
        bad.append("repo.retrieved 缺失：不知道这份证据是哪天的快照")
    if not isinstance(spec.get("facts"), list) or not spec["facts"]:
        return bad + ["facts 为空：没有证据就不该有外部数字"], numbers

    lines = transcript_lines(transcript) if transcript else []
    seen = set()
    for raw_fact in spec["facts"]:
        fact = dict(raw_fact)
        before = len(bad)          # numbers count only if this fact ends clean
        fid = fact.get("id") or "?"
        if fid in seen:
            bad.append("%s id 重复" % fid)
        seen.add(fid)
        if not fact.get("claim"):
            bad.append("%s 缺 claim（一句人能读懂的事实）" % fid)
        if not fact.get("url"):
            bad.append("%s 缺 url（读者要能自己回看）" % fid)

        # every file-backed anchor names a declared source, and the source must
        # pin the same commit. Checking this only for `lines` left the star count
        # (a json anchor) free to pair an old sha with a fresh snapshot
        # (review finding, round 5).
        if fact.get("kind") in ("lines", "json"):
            src = (spec.get("sources") or {}).get(fact.get("source"))
            if not src:
                bad.append("%s 引用了未登记的 source %r（json 与 lines 都要登记）"
                           % (fid, fact.get("source")))
            else:
                fact["file"] = src.get("file")
                if str(src.get("commit", ""))[:7] != commit[:7]:
                    bad.append("%s 的 source commit %s 与 repo.commit %s 不一致"
                               % (fid, str(src.get("commit"))[:7], commit[:7]))

        text, err = anchor_text(fact, base)
        if err:
            bad.append("%s %s" % (fid, err))
            continue

        if fact.get("kind") == "video":
            win = video_window(fact)
            if not win:
                bad.append("%s 的 t 不是 mm:ss 或 mm:ss-mm:ss：%r" % (fid, fact.get("t")))
                continue
            a, b = win
            if b <= a:
                bad.append("%s 的区间 %s 终点不晚于起点" % (fid, fact.get("t")))
            if duration and (a > duration + 1 or b > duration + 1):
                bad.append("%s 时间码 %s 超出原片 %.0fs（窗口两端都要在片长内）"
                           % (fid, fact.get("t"), duration))
            keys = fact.get("keywords") or []
            if not keys:
                bad.append("%s 没有 keywords：没有关键词就没有“说过这句话”的证据" % fid)
            hit = [ln for (la, lb, ln) in lines
                   if la <= b + 2 and lb >= a - 2]
            window_text = "\n".join(hit)
            if keys and not any(k in window_text for k in keys):
                bad.append("%s 的 %s 附近没有 %s：时间码指错了地方"
                           % (fid, fact.get("t"), " / ".join(keys)))
            if keys and not hit:
                bad.append("%s 的 %s 落在没有转写的区间" % (fid, fact.get("t")))
            # A video anchor licenses exactly what that window says. The window
            # text carries its own "[mm:ss-mm:ss]" prefix, so timecodes are
            # stripped before comparing — otherwise "6" came free with 00:06,
            # and substring matching let "9982" license "99".
            window_numbers = num_values(window_text)
            for raw in fact.get("numbers") or []:
                for token in declared_tokens(raw):
                    if not same_number(token, window_numbers):
                        bad.append("%s 的数字 %s 不在 %s 的逐字稿里：video 锚点只能证明说过的话"
                                   % (fid, token, fact.get("t")))
            if len(bad) == before:
                numbers |= scaled(fact.get("numbers") or [])
            continue

        hay = text if isinstance(text, str) else json.dumps(text, ensure_ascii=False)
        hay_numbers = num_values(hay)
        if fact.get("contains") and fact["contains"] not in hay:
            bad.append("%s 锚点里没有 %r：引用对不上" % (fid, fact["contains"]))
        for need in fact.get("contains_all") or []:
            if need not in hay:
                bad.append("%s 锚点里没有 %r（contains_all 少一项）" % (fid, need))
        if "equals" in fact and str(text).strip() != str(fact["equals"]).strip():
            bad.append("%s 锚点的值是 %r，不等于声明的 %r"
                       % (fid, text, fact["equals"]))
        counted = fact.get("count_of")
        count_value = None
        if counted is not None:
            # A bare string, an empty list, repeats, whitespace variants, or
            # substrings of one another all let the author choose the number
            # instead of the source: "macOS" as a string iterated to 5, and
            # ["macOS"," macOS"] counted as two (review findings, rounds 2-4).
            if not isinstance(counted, list):
                bad.append("%s 的 count_of 必须是数组，不能是 %s"
                           % (fid, type(counted).__name__))
            else:
                items = [str(c).strip() for c in counted]
                unique = list(dict.fromkeys(items))
                count_ok = True
                if not unique:
                    bad.append("%s 的 count_of 是空的：要么列全，要么删掉这个字段" % fid)
                    count_ok = False
                if any(not c for c in unique):
                    bad.append("%s 的 count_of 里有空条目：空字符串能被任何文本“找到”" % fid)
                    count_ok = False
                if len(unique) != len(items):
                    bad.append("%s 的 count_of 有重复项（%s）：数出来的数必须是独立条目"
                               % (fid, " / ".join(items)))
                    count_ok = False
                # disjoint matches: "mac" and "OS" both sit inside "macOS", so a
                # pair of partial words must not count as two platforms. Greedy
                # interval scheduling over every occurrence, earliest end first,
                # gives the largest set of non-overlapping hits.
                spans = []
                for item in unique:
                    # Latin items must stand on word boundaries: "mac"+"OS"
                    # tiled the word macOS and counted as two platforms.
                    left = r"(?<![A-Za-z0-9])" if re.match(r"[A-Za-z0-9]", item) else ""
                    right = r"(?![A-Za-z0-9])" if re.search(r"[A-Za-z0-9]$", item) else ""
                    for m in re.finditer(left + re.escape(item) + right, hay):
                        spans.append((m.start(), m.end(), item))
                spans.sort(key=lambda x: (x[1], x[0]))
                picked, last_end = set(), -1
                for st, en, item in spans:
                    if st >= last_end:
                        picked.add(item)
                        last_end = en
                missed = [c for c in unique if c not in picked]
                if missed:
                    bad.append("%s 的 count_of 里 %s 没出现在锚点（或与前面的条目重叠），数不出 %d"
                               % (fid, " / ".join(missed), len(unique)))
                    count_ok = False
                if count_ok:
                    count_value = len(unique) * 100

        # every declared number is checked, with no exemption: `count_of` adds a
        # count, it does not license the other numbers written on the same fact
        equals_text = str(fact.get("equals", ""))
        for raw in fact.get("numbers") or []:
            for token in declared_tokens(raw):
                if not same_number(token, hay_numbers) and not same_number(
                        token, num_values(equals_text)):
                    bad.append("%s 声明的数字 %s 在锚点里找不到：先改声明，别改锚点"
                               % (fid, token))
        # the whitelist is the set of facts that passed, not the set that was read.
        # The count is added here too: adding it earlier let a fact that failed
        # another check still contribute its derived count (review round 4).
        if len(bad) == before:
            numbers |= scaled(fact.get("numbers") or [])
            if count_value:
                numbers.add(count_value)
    return bad, numbers


def base_of(facts_path):
    return os.path.dirname(os.path.dirname(os.path.abspath(facts_path)))


def source_duration(base):
    meta = os.path.join(base, "source", "source.meta.json")
    if not os.path.isfile(meta):
        return 0.0
    data = read_json(meta)
    # fetch_bili.py writes duration_sec; hand-written fixtures often write
    # duration. Reading only one of them made the timecode gate dead code on the
    # CLI path, which is exactly the wiring bug this file is supposed to catch.
    for key in ("duration_sec", "duration"):
        try:
            value = float(data.get(key) or 0)
        except (TypeError, ValueError):
            value = 0.0
        if value:
            return value
    return 0.0


def load_and_verify(facts_path, transcript=""):
    """Used by check_narration / check_deck: verify, then hand back the whitelist.

    They used to re-scan the JSON instead, so a facts file that check_evidence
    had just rejected still supplied trusted numbers (review finding).
    """
    spec = read_json(facts_path)
    base = base_of(facts_path)
    spec["_base"] = base
    if not transcript:
        transcript = os.path.join(base, "source", "transcript", "transcript_clean.txt")
    if not os.path.isfile(transcript):
        return ["--evidence %s 无法校验：找不到逐字稿 %s" % (facts_path, transcript)], set()
    problems, numbers = verify(spec, source_duration(base),
                              open(transcript, encoding="utf-8").read())
    return problems, numbers


def _selftest():
    tmp = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmp, "evidence"), exist_ok=True)
    os.makedirs(os.path.join(tmp, "source", "transcript"), exist_ok=True)
    readme = ["line one", "Two platforms: macOS and Windows.", "Licence: AGPL-3.0",
              "Stars: 9982"]
    with open(os.path.join(tmp, "evidence", "README.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(readme) + "\n")
    with open(os.path.join(tmp, "evidence", "repo.json"), "w", encoding="utf-8") as f:
        json.dump({"stargazers_count": 9982}, f)
    transcript = ("[00:01-00:06] 先摸清你到底懂到哪\n"
                  "[00:06-00:12] 再从起点排到目标\n")
    spec = {
        "repo": {"commit": "cb25c8e49b", "retrieved": "2026-11-18"},
        "sources": {"README.md": {"file": "evidence/README.md", "commit": "cb25c8e49b"},
                    "repo.json": {"file": "evidence/repo.json", "commit": "cb25c8e49b"}},
        "facts": [
            {"id": "ok-lines", "claim": "协议", "kind": "lines", "source": "README.md",
             "lines": [3, 3], "contains": "AGPL-3.0", "numbers": ["3.0"],
             "url": "https://example.invalid/licence"},
            {"id": "ok-json", "claim": "星标", "kind": "json", "source": "repo.json",
             "pointer": "stargazers_count", "equals": 9982, "numbers": ["9982"],
             "url": "https://example.invalid/stars"},
            {"id": "ok-count", "claim": "两个平台", "kind": "lines", "source": "README.md",
             "lines": [2, 2], "count_of": ["macOS", "Windows"],
             "url": "https://example.invalid/platforms"},
            {"id": "ok-video", "claim": "先摸底", "kind": "video", "t": "00:01-00:06",
             "keywords": ["摸清"], "url": "https://example.invalid/video"},
        ],
        "_base": tmp,
    }
    good, good_numbers = verify(spec, 57.0, transcript)

    def mutate(fid, **kw):
        copy = json.loads(json.dumps(spec))
        copy["_base"] = tmp
        for f in copy["facts"]:
            if f["id"] == fid:
                f.update(kw)
        return verify(copy, 57.0, transcript)[0]

    cases = {
        "substring number": mutate("ok-json", numbers=["99"]),
        "timecode number": mutate("ok-video", numbers=["6"]),
        "duplicate count_of": mutate("ok-count", count_of=["macOS", "macOS"]),
        "empty count_of": mutate("ok-count", count_of=[]),
        "count_of empty entry": mutate("ok-count", count_of=["macOS", ""]),
        "count_of scalar": mutate("ok-count", count_of="macOS"),
        "count_of whitespace dup": mutate("ok-count", count_of=["macOS", " macOS"]),
        "count_of overlapping": mutate("ok-count", count_of=["mac", "OS"]),
        "video no keywords": mutate("ok-video", keywords=[]),
        "bad line": mutate("ok-lines", lines=[4, 4]),
        "bad text": mutate("ok-lines", contains="MIT"),
        "bad number": mutate("ok-json", numbers=["10000"]),
        "bad count": mutate("ok-count", count_of=["macOS", "Windows", "Linux"]),
        "bad video time": mutate("ok-video", t="00:20-00:24"),
        "bad keyword": mutate("ok-video", keywords=["完全不存在的话"]),
        "number under count_of": mutate("ok-count", numbers=["777"]),
        "number on video": mutate("ok-video", numbers=["777"]),
    }
    mismatch = json.loads(json.dumps(spec))
    mismatch["_base"] = tmp
    mismatch["sources"]["README.md"]["commit"] = "deadbeef"
    cases["bad src commit"] = verify(mismatch, 57.0, transcript)[0]
    cases["empty facts"] = verify({"repo": spec["repo"], "facts": [], "_base": tmp},
                                  57.0, transcript)[0]
    # duration wiring: a 57 s source must reject a 02:00 anchor even when the
    # transcript has a matching line, otherwise the field name is the only bug
    late_spec = json.loads(json.dumps(spec))
    late_spec["_base"] = tmp
    late_spec["facts"][3]["t"] = "02:00-02:06"
    late_transcript = transcript + "[02:00-02:06] 先摸清你到底懂到哪\n"
    cases["timecode past duration"] = verify(late_spec, 57.0, late_transcript)[0]
    late_end = json.loads(json.dumps(spec))
    late_end["_base"] = tmp
    late_end["facts"][3]["t"] = "00:50-01:10"
    cases["window end past duration"] = verify(late_end, 57.0, transcript)[0]
    reversed_spec = json.loads(json.dumps(spec))
    reversed_spec["_base"] = tmp
    reversed_spec["facts"][3]["t"] = "00:06-00:01"
    cases["reversed window"] = verify(reversed_spec, 57.0, transcript)[0]

    # unit folding: an anchor that says "5万元" must yield 50000, not 5
    unit_spec = {"repo": spec["repo"], "_base": tmp,
                 "sources": {"README.md": {"file": "evidence/README.md",
                                           "commit": "cb25c8e49b"}},
                 "facts": [{"id": "ok-unit", "claim": "预算", "kind": "lines",
                            "source": "README.md", "lines": [2, 2],
                            "contains": "5万元", "numbers": ["5万"], "url": "u"}]}
    open(os.path.join(tmp, "evidence", "README.md"), "w", encoding="utf-8").write(
        NL.join(["line one", "Budget: 5万元"]) + NL)
    unit_bad, unit_numbers = verify(unit_spec, 57.0, transcript)
    unit_ok = not unit_bad and unit_numbers == {50000 * 100}
    print("unit anchor (5万)       ->", "PASS" if unit_ok else
          "NO FAIL (broken): %s %s" % (unit_bad, sorted(unit_numbers)))
    open(os.path.join(tmp, "evidence", "README.md"), "w", encoding="utf-8").write(
        NL.join(readme) + NL)
    print("good                    ->", good or "PASS", sorted(good_numbers))
    for name, errs in cases.items():
        print("%-23s -> %s" % (name, errs or "NO FAIL (broken)"))
    ok = (unit_ok and not good and 3.0 * 100 in good_numbers and 2 * 100 in good_numbers
          and 9982 * 100 in good_numbers
          and all(cases.values())
          and 777 * 100 not in good_numbers)
    if not ok:
        return 1
    print("SELFTEST PASS negatives=%d" % len(cases))
    return 0


def main():
    argv = sys.argv[1:]
    if "--selftest" in argv:
        return _selftest()
    ap = argparse.ArgumentParser()
    ap.add_argument("facts")
    ap.add_argument("meta", nargs="?")
    ap.add_argument("transcript", nargs="?")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    base = base_of(a.facts)
    spec = read_json(a.facts)
    spec["_base"] = base
    duration = source_duration(base)
    if a.meta and os.path.isfile(a.meta):
        meta = read_json(a.meta)
        for key in ("duration_sec", "duration"):
            if meta.get(key):
                duration = float(meta[key])
                break
    transcript = open(a.transcript, encoding="utf-8").read() if (
        a.transcript and os.path.isfile(a.transcript)) else ""
    bad, numbers = verify(spec, duration, transcript)
    if not a.quiet:
        for fact in spec.get("facts") or []:
            print("%-10s %-10s %s" % (fact.get("id"), fact.get("kind"), fact.get("claim")))
    if bad:
        print("\n".join(bad))
        return 1
    print("PASS facts=%d duration=%.0fs numbers=%s" % (
        len(spec.get("facts") or []), duration,
        sorted(v // 100 if v % 100 == 0 else v / 100.0 for v in numbers)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
