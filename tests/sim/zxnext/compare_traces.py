#!/usr/bin/env python3
"""Compare two traces written by tb_zxnext_trace.vhd, cycle by cycle.

Each trace logs changes and the final sample. Full comparisons require equal
lengths. With --limit N, both traces must contain at least N cycles. Report
the first difference and how many cycles each field differs on.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import trace_fields  # noqa: E402

WORD = re.compile(rf"[0-9A-FXZ]{{{(trace_fields.WIDTH + 3) // 4}}}", re.IGNORECASE)


def changes(path: Path):
    with path.open() as trace:
        for line in trace:
            cycle, word = line.split()
            if not WORD.fullmatch(word):
                raise ValueError(f"{path}: invalid trace word at cycle {cycle}")
            yield int(cycle), word.upper()


def spans(path: Path):
    """Yield (exclusive end cycle, word) for each run of identical outputs."""
    rows = changes(path)
    initial = next(rows, None)
    if initial is None or initial[0] != 0:
        raise ValueError(f"{path}: trace must start at cycle 0")
    previous, previous_word = initial
    for cycle, word in rows:
        if cycle <= previous:
            raise ValueError(f"{path}: trace cycles must increase")
        yield cycle, previous_word
        previous, previous_word = cycle, word
    yield previous + 1, previous_word


def compare(left: Path, right: Path, limit: int | None = None):
    """(first difference or None, per-field differing-cycle counts, cycles compared)."""
    if limit is not None and limit <= 0:
        raise ValueError("--limit must be positive")
    left_spans = spans(left)
    right_spans = spans(right)
    left_run = next(left_spans)
    right_run = next(right_spans)
    counts: Counter[str] = Counter()
    first = None
    cycle = 0
    while left_run and right_run:
        left_end, left_word = left_run
        right_end, right_word = right_run
        stop = min(left_end, right_end)
        if limit is not None:
            stop = min(stop, limit)
        if left_word != right_word:
            a = trace_fields.decode(left_word)
            b = trace_fields.decode(right_word)
            fields = [name for name in a if a[name] != b[name]]
            for name in fields:
                counts[name] += stop - cycle
            if first is None:
                first = (cycle, fields, a, b)
        cycle = stop
        if cycle == limit:
            break
        if cycle == left_end:
            left_run = next(left_spans, None)
        if cycle == right_end:
            right_run = next(right_spans, None)
    if limit is not None:
        if cycle < limit:
            raise ValueError(f"traces cover only {cycle} of {limit} requested cycles in common")
    elif left_run or right_run:
        shorter = left if left_run is None else right
        raise ValueError(f"traces have different lengths: {shorter} ends after {cycle} cycles")
    return first, counts, cycle


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("left", type=Path)
    parser.add_argument("right", type=Path)
    parser.add_argument("--limit", type=int, help="require and compare the first N cycles of both traces")
    args = parser.parse_args()
    try:
        first, counts, end = compare(args.left, args.right, args.limit)
    except ValueError as exc:
        parser.error(str(exc))
    if first is None:
        print(f"identical over {end} cycles")
        return 0
    cycle, fields, a, b = first
    print(f"first difference at cycle {cycle}: {', '.join(fields)}")
    for name in fields:
        print(f"  {name}: {a[name]} vs {b[name]}")
    print("cycles differing, by field:")
    for name, count in counts.most_common():
        print(f"  {name:<12} {count}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
