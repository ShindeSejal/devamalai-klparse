"""CLI: python -m klparse EXPORTS_DIR --growers growers.csv --out out."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from decimal import Decimal
from pathlib import Path

from .models import REJECT_REASONS
from .parser import load_growers, parse_file


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="klparse", description="Parse KL-3 leaf-scale exports.")
    parser.add_argument("exports_dir", type=Path, help="folder that contains the .kl3 files")
    parser.add_argument("--growers", type=Path, required=True, help="path to growers.csv")
    parser.add_argument("--out", type=Path, default=Path("out"), help="output folder (created if missing)")
    return parser


def run(exports_dir: Path, growers_path: Path, out_dir: Path) -> int:
    """Process every .kl3 export in one loop and write the agreed output files."""
    if not exports_dir.is_dir():
        print(f"Error: exports folder not found: {exports_dir}", file=sys.stderr)
        return 1
    if not growers_path.is_file():
        print(f"Error: growers file not found: {growers_path}", file=sys.stderr)
        return 1

    summary = {
        "files_read": 0,
        "records_accepted": 0,
        "kg_accepted": 0.0,
        "rejected": dict.fromkeys(REJECT_REASONS, 0),
        "ignored_lines": 0,
        "truncated_files": [],
        "count_mismatch_files": [],
    }
    records = []
    rejects = []
    try:
        growers = load_growers(growers_path)
        for path in sorted(exports_dir.glob("*.kl3")):
            if not path.is_file():
                continue
            result = parse_file(path, growers)
            summary["files_read"] += 1
            records.extend(result.records)
            rejects.extend(result.rejects)
            summary["ignored_lines"] += result.ignored_lines
            if result.truncated:
                summary["truncated_files"].append(path.name)
            if result.count_mismatch:
                summary["count_mismatch_files"].append(path.name)
            for reject in result.rejects:
                summary["rejected"][reject.reason] += 1

        records.sort(key=lambda r: (r.centre_id, r.date, 0 if r.shift == "M" else 1, r.token))
        rejects.sort(key=lambda r: (r.source_file, r.line_no))
        summary["records_accepted"] = len(records)
        summary["kg_accepted"] = float(sum((r.kg for r in records), Decimal("0.00")))

        out_dir.mkdir(parents=True, exist_ok=True)
        with (out_dir / "collections.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
            for record in records:
                stream.write(json.dumps(record.to_json_dict(), ensure_ascii=True) + "\n")
        with (out_dir / "rejects.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["source_file", "line_no", "reason", "raw_line"])
            writer.writerows(reject.to_row() for reject in rejects)
        with (out_dir / "summary.json").open("w", encoding="utf-8", newline="\n") as stream:
            json.dump(summary, stream, indent=2)
            stream.write("\n")
    except (OSError, ValueError, KeyError, csv.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Read {summary['files_read']} files | Accepted {summary['records_accepted']} bags "
        f"({summary['kg_accepted']:.2f} kg) | Rejected {len(rejects)} | "
        f"Ignored {summary['ignored_lines']} | Truncated {len(summary['truncated_files'])} | "
        f"Count mismatches {len(summary['count_mismatch_files'])}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    return run(args.exports_dir, args.growers, args.out)


if __name__ == "__main__":
    sys.exit(main())
