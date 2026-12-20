"""Audit timing metadata only. Never infer a collection instant from a bare date."""
from collections import Counter
import csv
from datetime import date, datetime
import json
from pathlib import Path
import sys


def classify(raw):
    raw = (raw or "").strip()
    if not raw:
        return "missing"
    try:
        if len(raw) == 10:
            date.fromisoformat(raw)
            return "date_only"
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return "explicit_offset" if dt.utcoffset() is not None else "clock_without_offset"
    except ValueError:
        return "invalid"


def stamps_from(path):
    """Timestamps from a CSV with a sampled_at column, or a bathing-water JSON export."""
    path = Path(path)
    if path.suffix == ".csv":
        with path.open(newline="") as fh:
            return [r["sampled_at"] for r in csv.DictReader(fh)]
    items = json.loads(path.read_text())["result"]["items"]
    return [r["sampleDateTime"]["inXSDDateTime"]["_value"] for r in items]


def audit(paths):
    report = {}
    for path in paths:
        stamps = stamps_from(path)
        report[str(path)] = dict(rows=len(stamps), timing=dict(Counter(map(classify, stamps))))
    return {"sources": report}


if __name__ == "__main__":
    print(json.dumps(audit(sys.argv[1:]), indent=2))
