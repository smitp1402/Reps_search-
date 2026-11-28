"""Latency numbers from query log lines."""

import json

from evals.latency import latencies_from_lines, percentile, summary


def line(ms: int, tier: str = "grounded", door: str = "web") -> str:
    record = {"time": "t", "latency_ms": ms, "tier": tier, "door": door}
    return "INFO:query_log:" + json.dumps(record)


def test_percentile_uses_the_nearest_rank() -> None:
    values = [float(v) for v in range(1, 101)]

    assert percentile(values, 50) == 50
    assert percentile(values, 95) == 95
    assert percentile([7.0], 95) == 7


def test_only_query_log_lines_with_a_time_are_read() -> None:
    lines = [
        line(1200),
        "INFO:uvicorn:GET /api/health 200",
        line(800, "greeting"),
        "{bad",
    ]

    assert latencies_from_lines(lines) == {"grounded": [1200.0], "greeting": [800.0]}


def test_summary_gives_count_p50_and_p95_per_path_and_overall() -> None:
    lines = [line(ms) for ms in (100, 200, 300, 400)] + [line(50, "search_boundary")]

    result = summary(latencies_from_lines(lines))

    assert result["all"] == {"count": 5, "p50_ms": 200.0, "p95_ms": 400.0}
    assert result["search_boundary"]["count"] == 1
