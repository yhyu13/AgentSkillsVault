# -*- coding: utf-8 -*-
"""Structural + overflow gate on the real .pptx (not on a preview).

    python check_deck.py <project>/ppt/deck.pptx [--max-slides 16] [--json out.json]
                         [--transcript source/transcript/transcript_clean.txt]
                         [--duration 522] [--evidence evidence/facts.json]

Failures, all measured on the pptx XML through python-pptx:

  count     more than --max-slides, or zero slides
  trace     a slide whose notes carry neither 原片 mm:ss nor
            仓库 <file>#L<a>-L<b> @<sha7>. A slide that cannot be traced to a
            minute of the source, or to a line of a pinned commit, is an
            opinion slide. Repo traces require --evidence: the commit has to be
            the one the facts file declares, or the citation points nowhere.
  bounds    a shape that leaves the slide rectangle
  size      text under 8 pt
  overflow  estimated wrapped height above the shape height by more than 15%.
            Estimation is deliberate: no PowerPoint on this machine can render
            the pptx, so width is computed per character (CJK 1.0 em, Latin
            0.52 em) and compared with the frame. It under-reports: a pass here
            still needs the preview PNGs looked at.
  number    with --transcript, any figure on a slide that is not in the
            transcript. Slide copy is the most quotable surface of the deck, so
            it gets the same provenance rule as the narration. With --evidence
            the backed set also includes numbers that a verified fact declares,
            which is the only way a 57-second promo can show a star count
            without inventing one.

Exit 1 with a per-slide table of the worst offenders.
"""
import argparse
import json
import math
import os
import re
import sys

from pptx import Presentation
from pptx.util import Emu

TITLE_PT = 22
BODY_MIN_PT = 8.0        # footer/metadata sits at 8-9 pt; below 8 is unreadable on a projector
LINE_FACTOR = 1.45
INSET = 0.08          # inches, both sides
FILL_LIMIT = 1.15


def char_em(ch):
    return 1.0 if ord(ch) > 0x2E7F else 0.52


def est_lines(text, size_pt, width_in):
    """Estimated wrapped line count.

    Each paragraph costs one line before any wrapping, and the trailing first
    line is not free: the previous version started at 1 and never charged a
    paragraph, so a two-paragraph box that needed 4 lines was estimated at 3
    and could report fill 0.9 while really overflowing.
    """
    avail = max(0.2, width_in - INSET * 2) * 72.0
    lines, cursor = 0, 0.0
    for para in text.split("\n"):
        cursor = 0.0
        lines += 1
        if not para:
            continue
        for ch in para:
            w = char_em(ch) * size_pt
            if cursor + w > avail:
                lines += 1
                cursor = w
            else:
                cursor += w
    return lines


NL = chr(10)
SCALE = {"万": 10000.0, "千": 1000.0, "亿": 100000000.0}
FOLD = re.compile(r"(?<=\d)[,，](?=\d{3}(?!\d))")
STAMP_ANY = re.compile(r"\d{1,2}:\d{2}(?::\d{2})?")


def fold_thousands(text):
    return FOLD.sub("", str(text))


def number_value(scan, m):
    """The value a reader would say, including a 万/千/亿 suffix.

    Without this the deck gate read 5 and 5万 as the same number, so a transcript
    that said "5 个步骤" licensed a slide that said "5 万元" (review round 5).
    """
    raw = m.group().rstrip("%")
    value = float(raw)
    rest = scan[m.end():m.end() + 2]
    for unit, scale in SCALE.items():
        if rest.startswith(unit):
            value *= scale
            break
        if rest.startswith(" " + unit):
            value *= scale
            break
    return round(value, 3)


def identifier_at(scan, m):
    """True when the number is the tail of a latin identifier, not a quantity.

    "AGPL-3.0", "v1.2.3", "GPT-6" have letters immediately before the digit run.
    "777GB", "ROI 777 USD", "内存 777 GB" do not — they are quantities and must
    be anchored. The old rule only looked at the neighbouring character, so
    removing one space was enough to launder a number (review finding, round 4).
    """
    left = scan[:m.start()]
    return re.search(r"[A-Za-z][0-9.\-_]*$", left) is not None


def walk(shapes):
    """Leaf shapes, descending into groups. A group has no width/height of its
    own, so the geometry checks must run on its children (review round 4)."""
    for shape in shapes:
        kids = getattr(shape, "shapes", None)
        if kids is not None and not getattr(shape, "has_text_frame", False):
            for sub in walk(kids):
                yield sub
        else:
            yield shape


def shape_texts(shape):
    """Every string a reader can see in this shape, including table cells.

    A GraphicFrame holding a table has no text_frame, so the earlier version
    returned nothing for it and a whole table could carry unbacked figures
    (review finding, round 3).
    """
    out = []
    # A group has no text_frame; its children carry the copy. Not recursing left
    # an entire grouped block unchecked (review finding, round 4).
    if getattr(shape, "shapes", None) is not None and not getattr(shape, "has_text_frame", False):
        for sub in shape.shapes:
            out.extend(shape_texts(sub))
        return out
    # A picture's alt text is delivered copy too: screen readers and the
    # fallback view show it (review finding, round 5).
    try:
        nv = shape._element.nvPicPr
        descr = nv.cNvPr.get("descr") or ""
        if descr.strip():
            out.append((descr, 12.0))
    except Exception:
        pass
    if getattr(shape, "has_table", False):
        for row in shape.table.rows:
            for cell in row.cells:
                for para in cell.text_frame.paragraphs:
                    text = "".join(run.text for run in para.runs)
                    if text.strip():
                        out.append((text, 12.0))
        return out
    if not shape.has_text_frame:
        return out
    for para in shape.text_frame.paragraphs:
        text = "".join(run.text for run in para.runs)
        if not text.strip():
            continue
        size = None
        for run in para.runs:
            if run.font.size is not None:
                size = run.font.size.pt
                break
        if size is None:
            size = 18.0
        out.append((text, size))
    return out


def notes_text(slide):
    try:
        return slide.notes_slide.notes_text_frame.text or ""
    except Exception:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("--max-slides", type=int, default=16)
    ap.add_argument("--transcript", default="",
                    help="transcript_clean.txt: every slide figure must appear there")
    ap.add_argument("--duration", type=float, default=0.0,
                    help="source duration in seconds; timecodes beyond it fail")
    ap.add_argument("--evidence", default="",
                    help="evidence/facts.json: repo facts that may back a figure")
    ap.add_argument("--json", default="")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args()

    prs = Presentation(a.pptx)
    # Slide figures are almost always Arabic digits; Chinese numerals in copy are
    # ordinals and classifiers (第四版, 一篇). Checking digits only keeps the gate
    # usable, and a fabricated figure is what it is for.
    problems = []
    rows = []
    transcript_text = ""
    if a.transcript:
        transcript_text = open(a.transcript, encoding="utf-8").read()
        if len(re.findall(r"[一-鿿]", transcript_text)) < 200:
            problems.append("--transcript %s 不像逐字稿（汉字 < 200）："
                            "空文件过闸等于没有数字检查" % a.transcript)
    digit = re.compile(r"\d+(?:\.\d+)?%?")
    # compare values, not substrings: "9" must not be backed by "90 人"
    # timestamps are not quantities: without stripping them, "20" from [00:20-00:28]
    # would back an invented "20 人"
    tr_clean = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?", " ", transcript_text)
    tr_clean = re.sub(r"\[\d+\]", " ", tr_clean)
    tr_values = set()
    tr_folded = fold_thousands(tr_clean)
    for m2 in digit.finditer(tr_folded):
        tr_values.add(number_value(tr_folded, m2))
    repo_commit = ""
    sources = {}
    ev_base = ""
    ev_values = set()
    if a.evidence:
        ev = json.load(open(a.evidence, encoding="utf-8"))
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from check_evidence import load_and_verify
        # verify first: a facts file that check_evidence rejects must not hand
        # numbers to this gate, and it must not pass silently either
        ev_problems, ev_numbers = load_and_verify(a.evidence, a.transcript)
        if ev_problems:
            problems.extend("evidence: %s" % p for p in ev_problems)
        # kept apart on purpose: a figure backed only by evidence must still be
        # shown to come from the lines the slide cites, not just from the file
        ev_values = {round(v / 100.0, 3) for v in ev_numbers}
        repo_commit = str((ev.get("repo") or {}).get("commit") or "")
        sources = {k: (v or {}).get("file", "") for k, v in (ev.get("sources") or {}).items()}
        ev_base = os.path.dirname(os.path.dirname(os.path.abspath(a.evidence)))
    sw = prs.slide_width.inches
    sh = prs.slide_height.inches

    if not prs.slides:
        problems.append("pptx 没有幻灯片")
    if len(prs.slides) > a.max_slides:
        problems.append("幻灯片 %d 页，超过 %d" % (len(prs.slides), a.max_slides))

    for idx, slide in enumerate(prs.slides, 1):
        ev_only = []
        note = notes_text(slide)
        stamp = re.search(r"(\d{1,2}):(\d{2})(?:\s*[-–]\s*(\d{1,2}):(\d{2}))?", note)
        # Only a segment that *starts* with 仓库 is a citation. The caveat line
        # also mentions 仓库 ("仓库文档没这么写"), and treating that as a broken
        # cite made five correct slides fail. Split on the notes separator.
        # EVERY such segment is checked: taking only the first match let a second
        # malformed citation ride along behind a good one.
        cite_segments = [seg.strip() for seg in note.split("｜") if seg.strip().startswith("仓库")]
        has_cite = bool(cite_segments)
        # the 原片 side must be a whole segment too: prose that merely mentions
        # "原片 00:08-00:14" was accepted as provenance (review round 5)
        has_video_line = any(
            re.fullmatch(r"原片\s*\d{1,2}:\d{2}(?:\s*[-–—]\s*\d{1,2}:\d{2})?", seg.strip())
            for seg in note.split("｜"))
        for seg in cite_segments:
            m = re.fullmatch(r"仓库\s+(\S+?)#L(\d+)(?:-L(\d+))?\s*@\s*([0-9a-f]{7,40})", seg)
            if not m:
                problems.append("p%02d 仓库出处格式不完整（需要 <file>#L<a>-L<b> @<sha7>）：%s"
                                % (idx, seg[:40]))
                continue
            cited, lo, hi, sha = m.group(1), int(m.group(2)), m.group(3), m.group(4)
            hi = int(hi) if hi else lo
            if lo < 1 or hi < lo:
                problems.append("p%02d 仓库出处的行号区间不成立 L%d-L%d" % (idx, lo, hi))
            if not repo_commit:
                problems.append("p%02d 引用了仓库证据但没有传 --evidence" % idx)
                continue
            if not repo_commit.startswith(sha):
                problems.append("p%02d 引用的 commit %s 不是证据里的 %s"
                                % (idx, sha, repo_commit[:7]))
            if sources and cited not in sources:
                problems.append("p%02d 引用的 %s 不在证据的 sources 里" % (idx, cited))
                continue
            # a citation that points past the end of the snapshot sends the
            # reader to a line that does not exist
            rel = sources.get(cited)
            if rel and ev_base:
                path = os.path.join(ev_base, rel)
                if os.path.isfile(path):
                    count = len(open(path, encoding="utf-8").read().splitlines())
                    if hi > count:
                        problems.append("p%02d 引用 %s 第 %d 行，快照只有 %d 行"
                                        % (idx, cited, hi, count))
                else:
                    problems.append("p%02d 引用的快照文件不存在 %s" % (idx, rel))
        # Speaker notes ship inside the pptx, so they get the same figure gate.
        # Provenance segments are exempt by grammar (a timecode is not a claim);
        # free text is copy and is checked like the slide.
        if transcript_text:
            for seg in note.split("｜"):
                seg = seg.strip()
                if not seg or re.fullmatch(
                        r"原片\s*\d{1,2}:\d{2}(?:\s*[-–—]\s*\d{1,2}:\d{2})?", seg) or re.fullmatch(
                        r"仓库\s+\S+#L\d+(?:-L\d+)?\s*@\s*[0-9a-f]{7,40}", seg):
                    continue
                scan = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?", " ", fold_thousands(seg))
                for m2 in digit.finditer(scan):
                    token = m2.group()
                    value = number_value(scan, m2)
                    if value in tr_values:
                        continue
                    if identifier_at(scan, m2):
                        continue
                    if value in ev_values:
                        ev_only.append((token, value))
                        continue
                    problems.append("p%02d 备注里的数字 %s 不在逐字稿：%s"
                                    % (idx, token, seg[:26]))
        if not (has_video_line or has_cite):
            problems.append("p%02d 备注缺少原片时间或仓库出处" % idx)
        elif stamp:
            # 99:99 is a placeholder that used to pass this gate; so does a range
            # whose end is before its start, and an mm:ss past the source.
            pairs = [(int(stamp.group(1)), int(stamp.group(2)))]
            if stamp.group(3):
                pairs.append((int(stamp.group(3)), int(stamp.group(4))))
            secs = [m * 60 + s2 for m, s2 in pairs]
            for (m, s2), sec in zip(pairs, secs):
                # mm:ss means minutes < 60 unless a real duration says the source
                # is long enough for a 61:00-style timecode to be legitimate
                if s2 > 59 or (m > 59 and not (a.duration and sec <= a.duration + 1)):
                    problems.append("p%02d 时间码不合法 %02d:%02d" % (idx, m, s2))
                elif sec > 3 * 3600:
                    problems.append("p%02d 时间码超出片长范围 %02d:%02d" % (idx, m, s2))
                elif a.duration and sec > a.duration + 1:
                    problems.append("p%02d 时间码 %02d:%02d 超出原片 %.0fs"
                                    % (idx, m, s2, a.duration))
            if len(secs) == 2 and secs[1] < secs[0]:
                problems.append("p%02d 时间码区间倒置 %02d:%02d-%02d:%02d"
                                % (idx, pairs[0][0], pairs[0][1], pairs[1][0], pairs[1][1]))
        biggest = 0.0
        worst = (0.0, "")
        for shape in walk(slide.shapes):
            need_total, height = 0.0, shape.height.inches
            label = ""
            for text, size in shape_texts(shape):
                need_total += est_lines(text, size, shape.width.inches) * size * LINE_FACTOR / 72.0
                label = label or text[:26].replace(chr(10), " ")
            if height > 0 and need_total:
                fill = need_total / height
                if fill > worst[0]:
                    worst = (fill, label)
        tiny = []
        for shape in walk(slide.shapes):
            left, top = shape.left.inches, shape.top.inches
            width, height = shape.width.inches, shape.height.inches
            if left < -0.02 or top < -0.02 or left + width > sw + 0.02 or top + height > sh + 0.02:
                problems.append("p%02d 形状越界 %.2f,%.2f %.2fx%.2f"
                                % (idx, left, top, width, height))
            name = (shape.name or "").strip().lower()
            for text, size in shape_texts(shape):
                biggest = max(biggest, size)
                # footers carry the source timecode and duration, which nobody
                # speaks; a page number is not a claim either.
                # Exempt by shape identity, never by what the text looks like:
                # build_deck.js names the page number "pageno" and the source line
                # "provenance". A caveat box ("caveat") is checked like body copy,
                # and a hand-made deck that skips the names gets fully checked.
                # ...and a strict grammar for decks not built by build_deck.js:
                # exactly "原片 mm:ss-mm:ss", nothing else, so a caveat cannot
                # hide behind the prefix.
                # A shape *name* alone must not buy a free pass: renaming body
                # copy to "provenance" used to hide any figure. The name buys an
                # exemption only when the text is actually a page number or the
                # provenance grammar build_deck.js writes.
                t = text.strip()
                stamps = (re.fullmatch(r"\d{1,2}", t),
                          re.fullmatch(r"原片\s*\d{1,2}:\d{2}(?:\s*[-–—]\s*\d{1,2}:\d{2})?", t),
                          re.fullmatch(r"仓库\s+\S+#L\d+(?:-L\d+)?\s*@\s*[0-9a-f]{7,40}", t))
                is_footer = (
                    (name == "pageno" and stamps[0] is not None)
                    or (name == "item-index" and stamps[0] is not None)
                    or (name == "provenance" and (stamps[1] or stamps[2]) is not None)
                    or stamps[1] is not None
                )
                scan = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?", " ", fold_thousands(text))
                if transcript_text and not is_footer:
                    for m2 in digit.finditer(scan):
                        token = m2.group()
                        value = number_value(scan, m2)
                        if value in tr_values:
                            continue
                        # A digit glued to a latin token with no space is a model
                        # version or a unit (720p, GPT-6, AGPL-3.0), not a
                        # quantity. Requiring adjacency (no whitespace) matters:
                        # the old "latin somewhere within 3 chars" window let
                        # "ROI 777 USD" through (review finding, round 3).
                        if identifier_at(scan, m2):
                            continue
                        if value in ev_values:
                            ev_only.append((token, value))
                            continue
                        problems.append("p%02d 数字 %s 不在逐字稿：%s"
                                        % (idx, token,
                                           text[:26].replace(chr(10), " ")))
                if size < BODY_MIN_PT:
                    tiny.append((round(size, 1), text[:18]))
                lines = est_lines(text, size, width)
                need = lines * size * LINE_FACTOR / 72.0
                if height > 0:
                    fill = need / height
                    if fill > worst[0]:
                        worst = (fill, text[:26].replace("\n", " "))
        if biggest < TITLE_PT:
            problems.append("p%02d 没有标题级文字（最大 %.0fpt）" % (idx, biggest))
        if tiny:
            problems.append("p%02d 字号过小 %s" % (idx, tiny[:2]))
        if worst[0] > FILL_LIMIT:
            problems.append("p%02d 可能溢出 fill=%.2f 「%s」" % (idx, worst[0], worst[1]))
        # A page that shows a figure and cites lines that do not contain it sends
        # the reader to a place that proves something else. Only figures that are
        # NOT in the transcript are checked here: a transcript-backed figure has
        # its own provenance.
        if ev_only and not cite_segments:
            for token, value in ev_only:
                problems.append("p%02d 数字 %s 只在证据白名单里，但这一页没有仓库出处，读者无法回查"
                                % (idx, token))
        if ev_only and cite_segments:
            cited_text = []
            for seg in cite_segments:
                m = re.fullmatch(r"仓库\s+(\S+?)#L(\d+)(?:-L(\d+))?\s*@\s*[0-9a-f]{7,40}", seg)
                rel = sources.get(m.group(1)) if m else None
                path = os.path.join(ev_base, rel) if (rel and ev_base) else ""
                if not (path and os.path.isfile(path)):
                    continue
                lines = open(path, encoding="utf-8").read().splitlines()
                lo = int(m.group(2))
                hi = int(m.group(3)) if m.group(3) else lo
                cited_text.append(NL.join(lines[max(0, lo - 1):hi]))
            blob = fold_thousands(STAMP_ANY.sub(" ", NL.join(cited_text)))
            # same unit-aware reading as everywhere else: the cited line "5万元"
            # backs a page that says "5万元", not one that says "5" (round 7)
            have = {number_value(blob, m2) for m2 in digit.finditer(blob)}
            for token, value in ev_only:
                if value not in have:
                    problems.append("p%02d 数字 %s 只在证据白名单里，页面引用的那几行里没有它"
                                    % (idx, token))
        rows.append({"slide": idx, "title_pt": round(biggest, 1),
                     "max_fill": round(worst[0], 2), "note": note[:70]})

    # Master and layout copy is visible on every slide that inherits it, and it
    # lives outside slide.shapes (review finding, round 5).
    for master in prs.slide_masters:
        pages = [("母版", master)] + [("版式", lay) for lay in master.slide_layouts]
        for where, holder in pages:
            for shp in walk(holder.shapes):
                for text, _size in shape_texts(shp):
                    scan = re.sub(r"\d{1,2}:\d{2}(?::\d{2})?", " ", fold_thousands(text))
                    for m2 in digit.finditer(scan):
                        token = m2.group()
                        value = number_value(scan, m2)
                        if value in tr_values or value in ev_values:
                            continue
                        if identifier_at(scan, m2):
                            continue
                        problems.append("%s 里的数字 %s 不在逐字稿：%s"
                                        % (where, token, text[:26]))

    if not a.quiet:
        print("%-6s %-8s %-9s %s" % ("slide", "title", "fill", "notes"))
        for r in rows:
            print("%-6d %-8.1f %-9.2f %s" % (r["slide"], r["title_pt"], r["max_fill"], r["note"]))
    if a.json:
        json.dump({"slides": rows, "problems": problems}, open(a.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
    if problems:
        print("\n".join(problems))
        return 1
    print("PASS slides=%d size=%.2fx%.2f in" % (len(rows), sw, sh))
    return 0


if __name__ == "__main__":
    sys.exit(main())
