import json
import sys


def main():
    if len(sys.argv) != 2:
        print("usage: summarize.py <data.json>")
        return 2
    with open(sys.argv[1], encoding="utf-8") as handle:
        data = json.load(handle)
    print("keys:", len(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
