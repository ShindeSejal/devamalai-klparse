"""Create a reproducible ~100x export and measure parser performance.

Run from the project root:
    python -m tools.benchmark --file .bench/large.kl3 --generate
    python -m tools.benchmark --file .bench/large.kl3
"""
from __future__ import annotations

import argparse
import cProfile
import gc
import platform
import pstats
import statistics
import time
import tracemalloc
from pathlib import Path

from klparse import kl3_checksum, load_growers, parse_file


def generate(exports: Path, path: Path, growers: dict[str, str]) -> None:
    largest = max(sorted(exports.glob("*.kl3")), key=lambda p: p.stat().st_size)
    original = largest.read_text(encoding="utf-8-sig").splitlines()
    parsed = parse_file(largest, growers)
    if not parsed.records:
        raise ValueError("largest export has no accepted records")
    # Preserve original unit (including LB), date and numeric spelling.
    headers = [line.strip() for line in original if line.startswith("#") and not line.startswith("#END")]
    valid = [original[r.line_no - 1].strip().split("|")[:-1] for r in parsed.records]
    path.parent.mkdir(parents=True, exist_ok=True)
    target = largest.stat().st_size * 100
    written = 0
    count = 0
    with path.open("w", encoding="ascii", newline="\n") as stream:
        header = "\n".join(headers) + "\n"
        stream.write(header)
        written += len(header)
        while written + len("#END 0000\n") < target and count < 9999:
            fields = valid[count % len(valid)].copy()
            count += 1
            fields[1] = f"{count:04d}"
            body = "|".join(fields)
            line = f"{body}|{kl3_checksum(body)}\n"
            stream.write(line)
            written += len(line)
        stream.write(f"#END {count:04d}\n")
    print(f"Source: {largest.name} ({largest.stat().st_size} bytes)")
    print(f"Generated: {path} ({path.stat().st_size} bytes; "
          f"{path.stat().st_size / largest.stat().st_size:.2f}x; {count} R lines)")


def measure(path: Path, growers: dict[str, str], repeats: int) -> None:
    print(f"Python {platform.python_version()} on {platform.system()} {platform.machine()}")
    print(f"Input: {path.stat().st_size} bytes")
    times = []
    for _ in range(repeats):
        gc.collect()
        start = time.perf_counter()
        result = parse_file(path, growers)
        times.append(time.perf_counter() - start)
        if result.rejects or result.truncated or result.count_mismatch:
            raise ValueError("benchmark input did not parse cleanly")
        accepted = len(result.records)
        del result
    print(f"Accepted: {accepted}; rejected: 0")
    print(f"Median parse time ({repeats} unprofiled runs): {statistics.median(times):.6f} s")

    gc.collect()
    tracemalloc.start()
    result = parse_file(path, growers)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    del result
    print(f"Peak traced Python allocations: {peak / 1024 / 1024:.3f} MiB")

    profiler = cProfile.Profile()
    profiler.runcall(parse_file, path, growers)
    print("cProfile: top 10 by cumulative time")
    pstats.Stats(profiler).strip_dirs().sort_stats("cumulative").print_stats(10)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--exports", type=Path, default=Path("exports"))
    parser.add_argument("--growers", type=Path, default=Path("growers.csv"))
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--repeats", type=int, default=7)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    growers = load_growers(args.growers)
    if args.generate:
        generate(args.exports, args.file, growers)
    measure(args.file, growers, args.repeats)


if __name__ == "__main__":
    main()
