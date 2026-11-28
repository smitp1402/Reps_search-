"""p50 and p95 answer time from the query log.

Run with, for example:
    docker compose logs api | uv run --directory backend python -m evals.latency

Every question writes one query log line with `latency_ms` (the whole answer). This
groups them by path (grounded, refusal, ...) and prints the 50th and 95th percentile.
Time to first text is measured by the scenario runner (`evals.run_golden`).
"""

import json
import math
import sys
from collections.abc import Iterable

MARKER = "query_log"


def percentile(values: list[float], share: float) -> float:
    """Nearest-rank percentile: the value below which `share` percent of values fall."""
    ordered = sorted(values)
    rank = max(1, math.ceil(share / 100 * len(ordered)))
    return ordered[rank - 1]


def latencies_from_lines(lines: Iterable[str]) -> dict[str, list[float]]:
    """Answer times in milliseconds, per path, from any log text."""
    found: dict[str, list[float]] = {}
    for raw in lines:
        if MARKER not in raw or "{" not in raw:
            continue
        try:
            record = json.loads(raw[raw.index("{") :])
        except json.JSONDecodeError:
            continue
        if isinstance(record.get("latency_ms"), int | float):
            tier = str(record.get("tier") or "error")
            found.setdefault(tier, []).append(float(record["latency_ms"]))
    return found


def summary(by_tier: dict[str, list[float]]) -> dict[str, dict[str, float]]:
    everything = [value for values in by_tier.values() for value in values]
    groups = {"all": everything, **by_tier}
    return {
        name: {
            "count": len(values),
            "p50_ms": percentile(values, 50),
            "p95_ms": percentile(values, 95),
        }
        for name, values in groups.items()
        if values
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    result = summary(latencies_from_lines(sys.stdin))
    if not result:
        print("No query log lines with a time were found.")
        return 1
    for name, numbers in result.items():
        print(
            f"{name:24} {numbers['count']:5} questions"
            f"  p50 {numbers['p50_ms'] / 1000:.1f}s  p95 {numbers['p95_ms'] / 1000:.1f}s"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
