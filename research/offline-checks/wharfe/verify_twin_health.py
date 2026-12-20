#!/usr/bin/env python3
"""Verify a saved SwimSignal Wharfe health entry or site-built log offline."""

import argparse
import ast
import json
import sys
from pathlib import Path


def read_entry(text):
    try:
        document = json.loads(text)
    except json.JSONDecodeError as error:
        summaries = [line.split("site built: ", 1)[1] for line in text.splitlines()
                     if "site built: " in line]
        if len(summaries) != 1:
            raise ValueError("provide JSON or a log with exactly one site-built summary") from error
        document = ast.literal_eval(summaries[0])

    if not isinstance(document, dict):
        raise ValueError("expected a health object")
    entry = document.get("river_twin_log", document)
    if not isinstance(entry, dict) or type(entry.get("on")) is not bool:
        raise ValueError("missing or invalid river_twin_log entry")
    return entry


def verify(entry):
    state = entry.get("state")
    rows = entry.get("rows")
    if state == "ok":
        if entry["on"] and entry.get("no refresh") is not True and type(rows) is int and rows > 0:
            return 0, f"Confirmed by build health: {rows} Wharfe rows saved by this build."
        return 2, "Unverified: success requires an enabled logger and a positive integer row count."
    if "rows" in entry and (type(rows) is not int or rows != 0):
        return 2, f"Unverified: unexpected row count {rows!r} for state {state!r}."
    if entry.get("no refresh") is True:
        return 1, "No rows saved by this build: refresh was skipped."
    if not entry["on"]:
        return 1, "No rows saved by this build: Wharfe logging was disabled."
    if state == "slot done" and rows == 0:
        return 1, "Prior slot already had saved rows. This build saved 0."
    if state == "slot attempts used" and rows == 0:
        attempts = entry.get("attempts")
        detail = f" ({attempts})" if type(attempts) is int else ""
        return 1, f"Slot retry budget exhausted{detail}. This build saved 0."
    if state == "error":
        return 1, f"No confirmed write: the logger reported an error ({entry.get('error') or 'no details'})."
    if type(rows) is int and rows == 0 and isinstance(state, str) and state:
        return 1, f"No rows reported saved by this build ({state})."
    return 2, f"Unverified: missing or invalid result for state {state!r}."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="saved health JSON or build log path, or - for stdin")
    args = parser.parse_args()
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        code, message = verify(read_entry(text))
    except (OSError, ValueError, SyntaxError) as error:
        print(f"Unverified: {error}", file=sys.stderr)
        return 2
    print(message)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
