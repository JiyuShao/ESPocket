"""Deterministic host-only frame pacing measurement harness.

The harness consumes completed-frame timestamps rather than producer ``drawn``
counts.  It intentionally has no serial, device, or firmware dependencies so
performance regressions can be reproduced from a frozen trace in host tests.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterable


def measure_frame_pacing(
    completed_us: Iterable[int], *, window_us: int, target_period_us: int
) -> dict[str, int | float]:
    """Return cadence metrics for one completed-frame trace.

    ``completed_us`` contains monotonic timestamps for panel completions.  A
    trace with no completions is valid and reports zero FPS; callers can then
    distinguish an idle window from a stale FPS value.
    """
    if window_us <= 0 or target_period_us <= 0:
        raise ValueError("window_us and target_period_us must be positive")
    timestamps = [int(value) for value in completed_us]
    if any(value < 0 for value in timestamps):
        raise ValueError("completion timestamps must be non-negative")
    if timestamps != sorted(timestamps) or len(set(timestamps)) != len(timestamps):
        raise ValueError("completion timestamps must be strictly monotonic")
    intervals = [b - a for a, b in zip(timestamps, timestamps[1:])]
    expected_intervals = [max(1, (interval + target_period_us // 2) // target_period_us)
                          for interval in intervals]
    dropped = sum(max(0, periods - 1) for periods in expected_intervals)
    ordered = sorted(intervals)
    p95 = ordered[max(0, (len(ordered) * 95 + 99) // 100 - 1)] if ordered else 0
    return {
        "completed_frames": len(timestamps),
        "window_us": window_us,
        "completed_fps": len(timestamps) * 1_000_000 / window_us,
        "max_interval_us": max(intervals, default=0),
        "p95_interval_us": p95,
        "dropped_periods": dropped,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, help="JSON object with completed_us/window_us/target_period_us")
    args = parser.parse_args()
    data = json.loads(args.trace.read_text())
    result = measure_frame_pacing(
        data["completed_us"],
        window_us=int(data["window_us"]),
        target_period_us=int(data["target_period_us"]),
    )
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
