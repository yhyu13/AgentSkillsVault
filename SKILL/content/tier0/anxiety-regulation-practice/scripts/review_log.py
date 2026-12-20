"""Count practice attempts and reported outcomes without inferring symptoms."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
import json
from pathlib import Path


CHOICES = {
    "state": ("keyed-up", "low-energy", "mixed", "unsure"),
    "practice": ("orient", "exhale", "release", "move", "name", "small-step", "support", "other"),
    "after": ("easier", "same", "harder", "unsure"),
    "next_step": ("done", "adjusted", "paused", "unsure"),
}
HEADER = ("date", *CHOICES)


def inside_window(path, first, last):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if tuple(reader.fieldnames or ()) != HEADER:
            raise ValueError(f"Expected header {','.join(HEADER)}")
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"Line {reader.line_num}: wrong number of fields")
            try:
                day = date.fromisoformat(row["date"])
                if day.isoformat() != row["date"]:
                    raise ValueError()
            except ValueError as error:
                raise ValueError(f"Line {reader.line_num}: date must be YYYY-MM-DD") from error
            for key, allowed in CHOICES.items():
                if row[key] not in allowed:
                    raise ValueError(f"Line {reader.line_num}: {key} must be one of {', '.join(allowed)}")
            if first <= day <= last:
                yield row


def summarize(path, through, days):
    first = through - timedelta(days=days - 1)
    by_practice = defaultdict(lambda: {"after": Counter(), "next_step": Counter()})
    attempts = 0
    for row in inside_window(path, first, through):
        counts = by_practice[row["practice"]]
        counts["after"][row["after"]] += 1
        counts["next_step"][row["next_step"]] += 1
        attempts += 1
    return {
        "from": first.isoformat(),
        "through": through.isoformat(),
        "attempts": attempts,
        "by_practice": dict(by_practice),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("--through", type=date.fromisoformat, default=date.today())
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()
    if args.days < 1:
        parser.error("--days must be at least 1")
    try:
        result = summarize(args.log, args.through, args.days)
    except (OSError, ValueError, OverflowError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
