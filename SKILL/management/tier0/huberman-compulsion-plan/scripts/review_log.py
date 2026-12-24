#!/usr/bin/env python3
"""Check a single behavior log and summarize observed days. Python standard library only."""

import argparse
import csv
from datetime import date
import json
from pathlib import Path
import sys
from statistics import mean
from tempfile import TemporaryDirectory

FIELDS = ["date", "phase", "minutes", "episodes", "urge", "sleep_disrupted"]
PHASES = ("baseline", "experiment")


def optional_int(value, label, maximum=None):
    if value == "":
        return None
    number = int(value)
    if number < 0 or (maximum is not None and number > maximum):
        raise ValueError(f"invalid {label}: {value}")
    return number


def read_log(path):
    days = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, strict=True)
        if reader.fieldnames != FIELDS:
            raise ValueError("CSV header must match the daily template")
        for line, row in enumerate(reader, start=2):
            try:
                if None in row or any(value is None for value in row.values()):
                    raise ValueError("incorrect number of fields")
                day = date.fromisoformat(row["date"])
                if row["date"] != day.isoformat():
                    raise ValueError("date must use YYYY-MM-DD")
                if day in days:
                    raise ValueError("duplicate date")
                phase = row["phase"]
                if phase not in PHASES:
                    raise ValueError("unknown phase")
                sleep = row["sleep_disrupted"]
                if sleep not in ("yes", "no", ""):
                    raise ValueError("sleep_disrupted must be yes, no, or empty")
                metrics = {
                    "minutes": optional_int(row["minutes"], "minutes", maximum=1440),
                    "episodes": optional_int(row["episodes"], "episodes"),
                    "urge": optional_int(row["urge"], "urge", maximum=10),
                    "sleep_disrupted": None if sleep == "" else int(sleep == "yes"),
                }
                if all(value is None for value in metrics.values()):
                    raise ValueError("all metrics missing; omit the row")
                days[day] = (phase, metrics)
            except ValueError as error:
                raise ValueError(f"line {line}: {error}") from error
    if not days:
        raise ValueError("no observations")
    ordered = sorted(days.items())
    ranks = [PHASES.index(row[0]) for _, row in ordered]
    if ranks != sorted(ranks):
        raise ValueError("all baseline dates must precede the experiment")
    return ordered


def summarize(ordered):
    start, end = ordered[0][0], ordered[-1][0]
    span = (end - start).days + 1
    report = {
        "first_observed": start.isoformat(),
        "last_observed": end.isoformat(),
        "unlogged_days_within_observed_span": span - len(ordered),
    }
    for phase in PHASES:
        rows = [(day, metrics) for day, (tag, metrics) in ordered if tag == phase]
        result = {"logged_days": len(rows)}
        if rows:
            result["unlogged_days_within_phase_span"] = (
                (rows[-1][0] - rows[0][0]).days + 1 - len(rows)
            )
        for key in FIELDS[2:]:
            values = [metrics[key] for _, metrics in rows if metrics[key] is not None]
            result[key] = {"observed_days": len(values)}
            if values and key == "sleep_disrupted":
                result[key]["disrupted_days"] = sum(values)
            elif values:
                result[key]["mean"] = round(mean(values), 2)
        report[phase] = result
    before = report["baseline"]["minutes"]
    after = report["experiment"]["minutes"]
    if before["observed_days"] and after["observed_days"]:
        report["mean_minutes_change"] = round(after["mean"] - before["mean"], 2)
    report["limits"] = (
        "Descriptive only. Blank fields and missing dates are not zero. "
        "Gaps outside the first and last observed dates are unknown. "
        "Compare like windows and check changes in daily function."
    )
    return report


def self_test():
    root = Path(__file__).resolve().parents[1]
    report = summarize(read_log(root / "examples" / "phone-week.csv"))
    assert report["baseline"]["minutes"] == {"observed_days": 3, "mean": 46}
    assert report["experiment"]["minutes"] == {"observed_days": 6, "mean": 9.67}
    assert report["experiment"]["sleep_disrupted"] == {
        "observed_days": 6,
        "disrupted_days": 1,
    }
    assert report["experiment"]["urge"]["observed_days"] == 5
    assert report["unlogged_days_within_observed_span"] == 1
    assert report["mean_minutes_change"] == -36.33
    bad_cases = {
        "invalid urge": "2026-01-01,baseline,1,1,11,no\n",
        "duplicate date": "2026-01-01,baseline,1,1,1,no\n" * 2,
        "precede the experiment": (
            "2026-01-01,experiment,1,1,1,no\n"
            "2026-01-02,baseline,1,1,1,no\n"
        ),
        "all metrics missing": "2026-01-01,experiment,,,,\n",
    }
    with TemporaryDirectory() as folder:
        path = Path(folder) / "invalid.csv"
        for expected, body in bad_cases.items():
            path.write_text(",".join(FIELDS) + "\n" + body, encoding="utf-8")
            try:
                read_log(path)
            except ValueError as error:
                assert expected in str(error), str(error)
            else:
                raise AssertionError(f"accepted invalid case: {expected}")
    print("PASS: sample rollup and four rejected logs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", nargs="?", type=Path)
    parser.add_argument("--self-test", action="store_true")
    options = parser.parse_args()
    if options.self_test:
        self_test()
        return 0
    if options.csv_file is None:
        parser.error("provide a CSV path or --self-test")
    try:
        print(json.dumps(summarize(read_log(options.csv_file)), indent=2))
    except (OSError, UnicodeError, ValueError, csv.Error) as error:
        print(f"Invalid behavior log: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
