"""Validate and bind observed stage checks to current campaign assets."""
import argparse
from binascii import crc32
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree as ET

DAG = {
    "concept": (), "venue": ("concept",), "deck": ("venue",),
    "art-direction": (), "image": ("art-direction",),
    "script": (), "assets": ("script",), "storyboard": ("assets",),
    "test-shot": ("storyboard",), "cut": ("test-shot",),
}
MEDIA = {
    "deck": {".pptx", ".odp", ".html", ".pdf"},
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "test-shot": {".mp4", ".mov", ".webm"},
    "cut": {".mp4", ".mov", ".webm"},
}
BASE = ("brief", "identity", "style")


def text(value):
    return isinstance(value, str) and bool(value.strip())


def digest(file):
    h = sha256()
    with file.open("rb") as content:
        for chunk in iter(lambda: content.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def project_file(root, value):
    if not text(value) or Path(value).is_absolute() or Path(value).drive:
        raise ValueError("expected a project-relative file path")
    try:
        f = (root / value).resolve(strict=True)
        f.relative_to(root)
        if f.is_file() and f.stat().st_size:
            return f
    except (OSError, RuntimeError, ValueError):
        pass
    raise ValueError(f"file missing, empty, invalid, or outside project ({value})")


def png_ok(file):
    """Check required chunk order, completeness, and checksums."""
    with file.open("rb") as stream:
        if stream.read(8) != b"\x89PNG\r\n\x1a\n":
            return False
        chunks = set()
        while True:
            head = stream.read(8)
            if len(head) != 8:
                return False
            length, kind = int.from_bytes(head[:4], "big"), head[4:]
            if length > file.stat().st_size - stream.tell() - 4:
                return False
            if not chunks and (kind, length) != (b"IHDR", 13):
                return False
            crc = crc32(kind)
            pending = length
            while pending:
                part = stream.read(min(pending, 1024 * 1024))
                if not part:
                    return False
                crc = crc32(part, crc)
                pending -= len(part)
            if stream.read(4) != crc.to_bytes(4, "big"):
                return False
            if kind == b"IEND":
                return length == 0 and b"IDAT" in chunks and not stream.read(1)
            if kind != b"IDAT" or length > 0:
                chunks.add(kind)


def slides_ok(file, suffix):
    with zipfile.ZipFile(file) as archive:
        names = archive.namelist()
        if suffix == ".odp":
            office = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
            if not {"content.xml", "mimetype"} <= set(names):
                return False
            if archive.read("mimetype").strip() != b"application/vnd.oasis.opendocument.presentation":
                return False
            root = ET.fromstring(archive.read("content.xml"))
            return root.tag == office + "document-content" and root.find(f"{office}body/{office}presentation") is not None
        ns = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
        if not {"ppt/presentation.xml", "ppt/slides/slide1.xml"} <= set(names):
            return False
        presentation = ET.fromstring(archive.read("ppt/presentation.xml"))
        slide = ET.fromstring(archive.read("ppt/slides/slide1.xml"))
        return (
            presentation.tag == ns + "presentation"
            and presentation.find(f"{ns}sldIdLst/{ns}sldId") is not None
            and slide.tag == ns + "sld"
            and slide.find(f"{ns}cSld/{ns}spTree") is not None
        )


def pdf_ok(file):
    """Check PDF header, final EOF, and that startxref points to a cross-reference."""
    size = file.stat().st_size
    with file.open("rb") as stream:
        if not stream.read(8).startswith(b"%PDF-"):
            return False
        stream.seek(max(0, size - 4096))
        tail = stream.read()
        end = re.search(rb"startxref\s+(\d+)\s+%%EOF\s*\Z", tail)
        if end is None:
            return False
        offset = int(end.group(1))
        if not 8 <= offset < size:
            return False
        stream.seek(offset)
        xref = stream.read(4096)
        if xref.startswith(b"xref"):
            return bool(re.match(rb"xref\s+\d+\s+\d+\s+\d{10}\s+\d{5}\s+[nf]", xref))
        dictionary = xref.split(b"stream", 1)[0]
        return bool(re.match(rb"\d+\s+\d+\s+obj\b", dictionary)
                    and re.search(rb"/Type\s*/XRef\b", dictionary))


def format_ok(file, stage):
    suffix = file.suffix.lower()
    if suffix not in MEDIA.get(stage, {".md", ".txt", ".json"}):
        return False
    if suffix in {".md", ".txt", ".json", ".html"}:
        content = file.read_text(encoding="utf-8-sig")
        if suffix == ".json":
            return isinstance(json.loads(content), (dict, list))
        if suffix == ".html":
            return bool(re.search(r"<(?:html|main|section)(?:\s|>)", content, flags=re.I))
        return bool(content.strip())
    if suffix in {".pptx", ".odp"}:
        return slides_ok(file, suffix)
    with file.open("rb") as stream:
        header = stream.read(32)
    if suffix == ".pdf":
        return pdf_ok(file)
    if suffix == ".png":
        return png_ok(file)
    if suffix in {".jpg", ".jpeg"}:
        with file.open("rb") as stream:
            if not header.startswith(b"\xff\xd8\xff") or file.stat().st_size < 32:
                return False
            stream.seek(-2, 2)
            return stream.read() == b"\xff\xd9"
    if suffix == ".webp":
        return (len(header) >= 20 and header[0:4] == b"RIFF" and header[8:12] == b"WEBP"
                and int.from_bytes(header[4:8], "little") + 8 == file.stat().st_size
                and header[12:16] in {b"VP8 ", b"VP8L", b"VP8X"})
    valid_header = header.startswith(b"\x1a\x45\xdf\xa3") if suffix == ".webm" else header[4:8] == b"ftyp"
    probe = shutil.which("ffprobe")
    if not valid_header:
        return False
    if not probe:
        raise ValueError("video unverified: ffprobe is required to check its video stream and duration")
    outcome = subprocess.run(
        [probe, "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=codec_name:format=duration", "-of", "json", str(file)],
        capture_output=True, timeout=30,
    )
    if outcome.returncode != 0:
        return False
    doc = json.loads(outcome.stdout)
    return bool(doc.get("streams")) and float(doc.get("format", {}).get("duration", 0)) > 0


def shape(data, root):
    if not isinstance(data, dict) or not text(data.get("project")):
        raise ValueError("manifest requires a project title")
    targets = data.get("targets")
    if not isinstance(targets, list) or not targets or any(not isinstance(s, str) or s not in DAG for s in targets):
        raise ValueError(f"targets must name stages: {', '.join(DAG)}")
    inputs = data.get("inputs")
    if not isinstance(inputs, dict) or any(key not in inputs for key in BASE):
        raise ValueError("inputs must contain brief, identity, and style")
    try:
        hashes = {key: digest(project_file(root, value)) for key, value in sorted(inputs.items())}
    except (OSError, ValueError) as exc:
        raise ValueError(f"inputs: {exc}") from exc
    stages = data.get("stages")
    if not isinstance(stages, dict) or any(key not in DAG or not isinstance(value, dict) for key, value in stages.items()):
        raise ValueError("stages must map known stage IDs to objects")
    return targets, hashes, stages


def links(stage, record):
    uses = record.get("uses", [])
    if not isinstance(uses, list) or any(not isinstance(d, str) or d not in DAG for d in uses):
        raise ValueError(f"{stage}: uses must contain known upstream stage IDs")
    return tuple(dict.fromkeys((*DAG[stage], *uses)))


def snapshot(record, stage, root, inputs, dependencies):
    file = project_file(root, record.get("artifact"))
    if not format_ok(file, stage):
        raise ValueError(f"{stage} artifact format invalid: {record.get('artifact')}")
    extras = record.get("supporting", [])
    if not isinstance(extras, list):
        raise ValueError("supporting must be a list of project-relative files")
    supporting = {p: digest(project_file(root, p)) for p in extras if text(p)}
    if len(supporting) != len(extras):
        raise ValueError("supporting must contain distinct project-relative files")
    checks = record.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ValueError("checks must capture observed evidence")
    observations = []
    for item in checks:
        if not isinstance(item, dict) or not text(item.get("criterion")) or not text(item.get("observation")):
            raise ValueError("each check needs criterion and observation")
        observations.append({"criterion": item["criterion"], "observation": item["observation"]})
    return {
        "artifact": {record["artifact"]: digest(file)}, "supporting": supporting,
        "inputs": inputs, "upstream": dependencies, "checks": observations,
    }


def assess(data, root, record_stage=None):
    targets, inputs, stages = shape(data, root)
    receipts, states, visiting = {}, {}, set()

    def visit(stage):
        if stage in states:
            return
        if stage in visiting:
            raise ValueError(f"stage cycle through {stage}")
        visiting.add(stage)
        record = stages.get(stage, {})
        dependencies = links(stage, record)
        for dependency in dependencies:
            visit(dependency)
        visiting.remove(stage)
        waits = [dep for dep in dependencies if dep not in receipts]
        if record.get("state") == "blocked" and stage != record_stage:
            reason = record.get("reason")
            next_step = record.get("next")
            if not text(reason) or not text(next_step):
                states[stage] = ("BLOCKED", "add reason and next to explain the missing capability, input or check")
            else:
                states[stage] = ("BLOCKED", f"{reason} / 下一步 {next_step}")
        elif waits:
            states[stage] = ("WAITING", f"complete upstream {', '.join(waits)}")
        elif stage != record_stage and record.get("state") != "ready":
            states[stage] = ("DRAFT", "produce the artifact, inspect it, and record observed checks")
        else:
            try:
                expected = snapshot(record, stage, root, inputs, {dep: receipts[dep] for dep in dependencies})
                serialized = json.dumps(expected, sort_keys=True, ensure_ascii=False).encode("utf-8")
                stamp = sha256(serialized).hexdigest()
                if stage != record_stage and stamp != record.get("receipt"):
                    raise ValueError("missing or stale receipt; review the changed files before recording again")
            except (ValueError, OSError, ET.ParseError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
                states[stage] = ("BLOCKED", str(exc))
            else:
                receipts[stage] = stamp
                states[stage] = ("READY", record["artifact"])

    requested = [record_stage] if record_stage else targets
    for target in requested:
        visit(target)
    return states, receipts, all(stage in receipts for stage in requested)


def save_record(path, old, data, stage, stamp):
    record = data["stages"][stage]
    record.update({"state": "ready", "receipt": stamp})
    record.pop("reason", None)
    record.pop("next", None)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                     dir=path.parent, delete=False, prefix=".manifest-") as temp:
        json.dump(data, temp, indent=2, ensure_ascii=False)
        temp.write("\n")
        pending = Path(temp.name)
    try:
        if path.read_bytes() != old:
            raise ValueError("manifest changed while checking; reread it and retry")
        pending.replace(path)
    finally:
        pending.unlink(missing_ok=True)


def self_test():
    example = Path(__file__).resolve().parents[1] / "examples" / "desk-lamp"
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "sample"
        shutil.copytree(example, root)
        data = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        states, _, ok = assess(data, root)
        assert ok and all(states[name][0] == "READY" for name in ("deck", "image", "storyboard")), states

        original_pptx = (root / "pitch.pptx").read_bytes()
        (root / "pitch.pptx").write_text("placeholder", encoding="utf-8")
        states, _, ok = assess(data, root)
        assert not ok and states["deck"][0] == "BLOCKED", states
        with zipfile.ZipFile(root / "pitch.pptx", "w") as fake:
            fake.writestr("ppt/presentation.xml", "not XML")
            fake.writestr("ppt/slides/slide1.xml", "not XML")
        states, _, ok = assess(data, root, "deck")
        assert not ok and states["deck"][0] == "BLOCKED", states
        (root / "pitch.pptx").write_bytes(original_pptx)

        broken_pdf = root / "broken.pdf"
        broken_pdf.write_bytes(b"%PDF-1.7\n" + bytes(55))
        broken = deepcopy(data)
        broken["stages"]["deck"]["artifact"] = broken_pdf.name
        states, _, ok = assess(broken, root, "deck")
        assert not ok and states["deck"][0] == "BLOCKED", states

        png = root / "hero.png"
        original_png = png.read_bytes()
        png.write_bytes(original_png[:33])
        states, _, ok = assess(data, root, "image")
        assert not ok and states["image"][0] == "BLOCKED", states
        png.write_bytes(original_png)

        fake_video = root / "broken.mp4"
        fake_video.write_bytes(b"\x00\x00\x00\x20ftypmp42" + bytes(20))
        broken = deepcopy(data)
        broken["stages"]["test-shot"] = {"state": "draft", "artifact": fake_video.name,
            "checks": [{"criterion": "Inspect the video", "observation": "faked playback"}]}
        states, _, ok = assess(broken, root, "test-shot")
        assert not ok and states["test-shot"][0] == "BLOCKED", states

        revision = root / "identity.md"
        original_identity = revision.read_bytes()
        revision.write_text("Changed product geometry", encoding="utf-8")
        states, _, ok = assess(data, root)
        assert not ok and states["storyboard"][0] == "WAITING", states
        revision.write_bytes(original_identity)

        test = deepcopy(data)
        test["targets"].append("cut")
        states, _, ok = assess(test, root)
        assert not ok and states["storyboard"][0] == "READY" and states["test-shot"][0] == "BLOCKED" and states["cut"][0] == "WAITING", states

        test = deepcopy(data)
        test["stages"]["storyboard"]["uses"] = ["cut"]
        try:
            assess(test, root)
        except ValueError as exc:
            assert "cycle" in str(exc)
        else:
            raise AssertionError("stage cycle accepted")

        test = deepcopy(data)
        outside = root.parent / "outside.md"
        outside.write_text("outside", encoding="utf-8")
        test["stages"]["assets"]["artifact"] = "../outside.md"
        states, _, ok = assess(test, root)
        assert not ok and states["assets"][0] == "BLOCKED", states
    print("PASS three lanes, corrupt PPTX/PDF/PNG/MP4, changed identity, partial delivery, cycle, outside artifact")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, nargs="?")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", choices=DAG, help="bind a stage's observed checks to its current files")
    mode.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        self_test()
        return 0
    if args.manifest is None:
        parser.error("provide a manifest path or --self-test")
    try:
        path = args.manifest.resolve(strict=True)
        old = path.read_bytes()
        data = json.loads(old.decode("utf-8-sig"))
        result, receipts, ok = assess(data, path.parent, args.record)
        if args.record and ok:
            save_record(path, old, data, args.record, receipts[args.record])
        for name, (state, message) in result.items():
            print(f"{state:7} {name}: {message}")
    except (OSError, ValueError) as exc:
        print(f"BLOCKED manifest: {exc}", file=sys.stderr)
        return 1
    print("Checks cover files, stage dependencies, and recorded observations.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
