#!/usr/bin/env python3
"""Index raw prompt text for citation; never classify, grade, or execute it."""

import argparse
import hashlib
import json
import sys
from pathlib import Path


def parse_line_range(value):
    try:
        first, last = map(int, value.split(":"))
    except ValueError as error:
        raise argparse.ArgumentTypeError("use START:END, e.g. 10:25") from error
    if not 1 <= first <= last:
        raise argparse.ArgumentTypeError("require 1 <= START <= END")
    return first, last


def index_source(path, encoding="utf-8-sig", line_range=None):
    raw = path.read_bytes()
    text = raw.decode(encoding)
    if "\x00" in text or not text.strip():
        raise ValueError("input must be non-empty text without NUL bytes")

    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines[-1] == "":
        lines.pop()
    first, last = line_range or (1, len(lines))
    if not 1 <= first <= last <= len(lines):
        raise ValueError(f"requested lines {first}:{last} outside source (1:{len(lines)})")

    return {
        "kind": "prompt_source_index",
        "source": str(path),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "encoding": encoding,
        "line_count": len(lines),
        "lines": [
            {"line": number, "text": line}
            for number, line in enumerate(lines[first - 1:last], first)
        ],
    }


def display_line(text):
    return "".join(character if character.isprintable() or character == "\t"
                   else ascii(character)[1:-1] for character in text)


def render_index(index):
    heading = f"Source index (not a review): {display_line(index['source'])}"
    fingerprint = f"SHA-256: {index['sha256']} ({index['line_count']} source lines)"
    width = len(str(index["line_count"]))
    numbered = [f"{entry['line']:>{width}} | {display_line(entry['text'])}" for entry in index["lines"]]
    return "\n".join([heading, fingerprint, *numbered])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", type=Path, help="local text or Markdown file")
    parser.add_argument("--lines", type=parse_line_range, metavar="START:END",
                        help="select a 1-based inclusive range, without renumbering")
    parser.add_argument("--encoding", choices=("utf-8-sig", "gb18030", "utf-16"),
                        default="utf-8-sig", help="declared encoding (default: UTF-8)")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="write a JSON index to stdout")
    output.add_argument("--out", type=Path, help="write the JSON index to a new file")
    args = parser.parse_args(argv)

    try:
        index = index_source(args.prompt, args.encoding, args.lines)
        if args.json or args.out:
            serialized = json.dumps(index, ensure_ascii=False, indent=2) + "\n"
            if args.out:
                with args.out.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(serialized)
            else:
                sys.stdout.write(serialized)
        else:
            print(render_index(index))
    except UnicodeDecodeError:
        parser.exit(2, f"Input is not valid {args.encoding}; use --encoding or convert to UTF-8.\n")
    except (OSError, ValueError) as error:
        parser.exit(2, f"Could not create source index: {error}\n")
    return 0


if __name__ == "__main__":
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
