"""Shape check for your output folder. It does NOT tell you if your counts are right.

Usage:  python tools/check_output.py out

It checks that collections.jsonl, rejects.csv and summary.json exist, have the
agreed shape, and agree with each other. Fix every FAIL line before you submit.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

KEYS = ["centre_id", "date", "shift", "token", "grower_code", "time", "kg", "flc", "moisture",
        "leaf", "source_file", "line_no"]
REASONS = {"malformed", "bad_checksum", "duplicate_token", "unknown_grower", "inactive_grower",
           "qty_out_of_range", "flc_out_of_range", "moisture_out_of_range", "cancelled"}
SUMMARY_KEYS = {"files_read", "records_accepted", "kg_accepted", "rejected", "ignored_lines",
                "truncated_files", "count_mismatch_files"}

problems = 0


def report(ok: bool, message: str) -> None:
    global problems
    print(("PASS  " if ok else "FAIL  ") + message)
    if not ok:
        problems += 1


def main(out: Path) -> int:
    jl, rj, sm = out / "collections.jsonl", out / "rejects.csv", out / "summary.json"
    for p in (jl, rj, sm):
        report(p.exists(), f"{p.name} exists")
    if problems:
        return 1

    records, bad_lines = [], 0
    for n, line in enumerate(jl.read_text(encoding="utf-8").splitlines(), 1):
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            bad_lines += 1
    report(bad_lines == 0, "every line of collections.jsonl is valid JSON")
    report(all(list(r.keys()) == KEYS for r in records), "every record has exactly the agreed keys, in order")
    report(all(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r.get("date"))) for r in records), "dates are YYYY-MM-DD")
    report(all(r.get("shift") in ("M", "E") for r in records), "shift is M or E")
    report(all(re.fullmatch(r"G\d{4}", str(r.get("grower_code"))) for r in records), "grower codes are upper case G + 4 digits")
    report(all(r.get("leaf") in ("clonal", "seedling") for r in records), "leaf is clonal or seedling")
    report(all(isinstance(r.get(k), (int, float)) for r in records for k in ("kg", "flc", "moisture")),
           "kg, flc and moisture are JSON numbers, not strings")
    report(all(0.50 <= float(r.get("kg", 0)) <= 120.00 for r in records), "all kg values are inside 0.50-120.00")
    keys = [(r.get("centre_id"), r.get("date"), r.get("shift"), r.get("token")) for r in records]
    report(len(keys) == len(set(keys)), "no two records share centre + date + shift + token")
    order = [(k[0], k[1], 0 if k[2] == "M" else 1, k[3]) for k in keys]
    report(order == sorted(order), "records are sorted by centre, date, shift (M first), token")

    with open(rj, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    report(bool(rows) and rows[0] == ["source_file", "line_no", "reason", "raw_line"], "rejects.csv has the agreed header")
    body = rows[1:]
    report(all(len(r) == 4 and r[2] in REASONS for r in body), "every reject has a known reason code")

    summary = json.loads(sm.read_text(encoding="utf-8"))
    report(set(summary) == SUMMARY_KEYS, "summary.json has exactly the agreed keys")
    report(summary.get("records_accepted") == len(records), "summary records_accepted equals lines in collections.jsonl")
    rejected = summary.get("rejected", {})
    report(isinstance(rejected, dict) and sum(rejected.values()) == len(body),
           "summary rejected counts add up to the rows in rejects.csv")
    total = round(sum(float(r["kg"]) for r in records), 2)
    try:
        ok = abs(float(summary.get("kg_accepted")) - total) < 0.05
    except (TypeError, ValueError):
        ok = False
    report(ok, "summary kg_accepted equals the sum of kg in collections.jsonl")

    print()
    print("All shape checks passed." if problems == 0 else f"{problems} check(s) failed.")
    return 0 if problems == 0 else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(Path(sys.argv[1])))
