#!/usr/bin/env python3
"""Reproducible O(N + M) and re.ASCII causal benchmark for hooks/grounding_guard.py."""
from __future__ import annotations

import math
import re
import statistics
import sys
import time
from collections.abc import Callable
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

from grounding_guard import TOKEN_RX, ungrounded_tokens

SIZES: tuple[tuple[str, int], ...] = (
    ("1K", 1024),
    ("4K", 4096),
    ("16K", 16384),
    ("64K", 65536),
)
CONTROL_SIZES: tuple[tuple[str, int], ...] = (
    ("4K", 4096),
    ("16K", 16384),
)


def _make_unique_miss_pair(target_chars: int) -> tuple[str, str]:
    cand_parts: list[str] = []
    src_parts: list[str] = []
    idx = 0
    total = 0
    while total < target_chars:
        c_tok = f"id-{idx:06d}"
        s_tok = f"src-{idx:06d}"
        cand_parts.append(c_tok)
        src_parts.append(s_tok)
        total += len(c_tok) + 1
        idx += 1
    return " ".join(cand_parts)[:target_chars], " ".join(src_parts)[:target_chars]


def _bench_median(fn: Callable[[], object], *, repeats: int) -> float:
    samples: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    return statistics.median(samples)


def _log_log_slope(ns: list[int], ts: list[float]) -> float:
    xs = [math.log(n) for n in ns]
    ys = [math.log(max(t, 1e-9)) for t in ts]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    if denom == 0.0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom


def _build_scaling_workloads() -> list[tuple[str, Callable[[int], tuple[str, str]]]]:
    return [
        ('"a-1." * k (O(N^2) reproducer)', lambda n: ("a-1." * (n // 4), "a-1." * (n // 4))),
        ("Unique high-miss fallback tokens", _make_unique_miss_pair),
        ('"中" * N (CJK + re.ASCII)', lambda n: ("中" * n, "中" * n)),
        ('"é" * N (Latin-acc + re.ASCII)', lambda n: ("é" * n, "é" * n)),
    ]


def _run_scaling_table() -> list[str]:
    lines = [
        "### O(N + M) Scaling (`ungrounded_tokens`)",
        "",
        "| Workload | 1K (ms) | 4K (ms) | 16K (ms) | 64K (ms) | 64K / 1K | Slope (alpha) |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for label, builder in _build_scaling_workloads():
        ns: list[int] = []
        ts: list[float] = []
        for _, n in SIZES:
            cand, src = builder(n)
            dt = _bench_median(lambda c=cand, s=src: ungrounded_tokens(c, s), repeats=5)
            ns.append(n)
            ts.append(dt)
        ratio = ts[-1] / max(ts[0], 1e-9)
        alpha = _log_log_slope(ns, ts)
        cells = [f"{t * 1000:.2f}" for t in ts]
        lines.append(
            f"| {label} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} "
            f"| {ratio:.1f}x | {alpha:.2f} |"
        )
    return lines


def _run_ascii_control_table() -> list[str]:
    no_ascii_rx = re.compile(TOKEN_RX.pattern)
    # Warm regex engine once on tiny input
    sum(1 for _ in no_ascii_rx.finditer("中"))
    sum(1 for _ in TOKEN_RX.finditer("中"))

    lines = [
        "",
        "### Causal Control: `TOKEN_RX` Without `re.ASCII` vs With `re.ASCII`",
        "",
        "| Input | Size | Without `re.ASCII` (ms) | With `re.ASCII` (ms) | Speedup |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, ch in (('"中" * N (CJK)', "中"), ('"é" * N (Latin-acc)', "é")):
        for size_label, n in CONTROL_SIZES:
            payload = ch * n
            t_no = _bench_median(
                lambda p=payload: sum(1 for _ in no_ascii_rx.finditer(p)),
                repeats=1,
            )
            t_yes = _bench_median(
                lambda p=payload: sum(1 for _ in TOKEN_RX.finditer(p)),
                repeats=5,
            )
            speedup = t_no / max(t_yes, 1e-9)
            lines.append(
                f"| {label} | {size_label} ({n}) | {t_no * 1000:.2f} | {t_yes * 1000:.2f} | {speedup:.1f}x |"
            )
    return lines


def main() -> int:
    """Run scaling and causal-control benchmarks and print Markdown tables."""
    t_start = time.perf_counter()
    # Warmup
    ungrounded_tokens("a-1. 123", "a-1. 123")

    out_lines: list[str] = []
    out_lines.extend(_run_scaling_table())
    out_lines.extend(_run_ascii_control_table())
    elapsed = time.perf_counter() - t_start
    out_lines.append("")
    out_lines.append(f"_Total benchmark wall time: {elapsed:.2f}s_")
    sys.stdout.write("\n".join(out_lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
