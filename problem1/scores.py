"""Task 2: fetch students' test scores from an API, compute the average, draw a bar chart.

Example (start the mock API first with `python problem1/mock_api.py`):
    python problem1/scores.py --api-url http://127.0.0.1:8000/students --out scores_chart.png
"""

from __future__ import annotations

import argparse
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import mean, median
from typing import Any

import matplotlib

matplotlib.use("Agg")  # draw to a file; no display needed
import matplotlib.pyplot as plt  # noqa: E402

try:
    from http_utils import fetch_json
except ImportError:  # pragma: no cover
    from problem1.http_utils import fetch_json


@dataclass(frozen=True)
class Score:
    name: str
    score: float


def parse_scores(payload: Any) -> tuple[list[Score], list[str]]:
    """Return (valid scores, reasons for each skipped record)."""
    if isinstance(payload, dict):
        payload = payload.get("students", [])
    valid, skipped = [], []
    for i, item in enumerate(payload if isinstance(payload, list) else []):
        if not isinstance(item, dict):
            skipped.append(f"record {i}: not an object")
            continue
        name = item.get("name")
        raw = item.get("score")
        if not isinstance(name, str) or not name.strip():
            skipped.append(f"record {i}: missing name")
            continue
        if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
            skipped.append(f"{name}: missing score")
            continue
        try:
            value = float(raw)
        except ValueError:
            skipped.append(f"{name}: score {raw!r} is not a number")
            continue
        if not math.isfinite(value) or not 0 <= value <= 100:
            skipped.append(f"{name}: score {raw!r} is outside 0-100")
            continue
        valid.append(Score(name.strip()[:40], value))
    return valid, skipped


def summarize(scores: list[Score]) -> dict:
    if not scores:
        raise ValueError("No valid scores to summarize")
    values = [s.score for s in scores]
    return {
        "count": len(values),
        "average": round(mean(values), 2),
        "median": round(median(values), 2),
        "highest": max(scores, key=lambda s: s.score),
        "lowest": min(scores, key=lambda s: s.score),
    }


def plot_scores(scores: list[Score], average: float, out: Path) -> Path:
    ordered = sorted(scores, key=lambda s: s.score, reverse=True)
    names = [s.name for s in ordered]
    values = [s.score for s in ordered]
    colors = ["#2a9d8f" if v >= average else "#e76f51" for v in values]

    fig, ax = plt.subplots(figsize=(max(6, len(names) * 0.7), 4.5))
    bars = ax.bar(names, values, color=colors)
    ax.axhline(average, color="#264653", linestyle="--", linewidth=1.5, label=f"Average = {average:.2f}")
    ax.bar_label(bars, fmt="%.0f", padding=2, fontsize=8)
    ax.set_ylim(0, 105)
    ax.set_ylabel("Score (out of 100)")
    ax.set_title("Student test scores (green: at or above average, red: below)")
    ax.legend(loc="upper right")
    ax.spines[["top", "right"]].set_visible(False)
    plt.xticks(rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Average student scores from an API and plot them.")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000/students")
    parser.add_argument("--out", type=Path, default=Path("scores_chart.png"))
    args = parser.parse_args(argv)

    scores, skipped = parse_scores(fetch_json(args.api_url))
    stats = summarize(scores)
    plot_scores(scores, stats["average"], args.out)

    print(f"Students: {stats['count']}")
    print(f"Average score: {stats['average']}")
    print(f"Median score:  {stats['median']}")
    print(f"Highest: {stats['highest'].name} ({stats['highest'].score:g})")
    print(f"Lowest:  {stats['lowest'].name} ({stats['lowest'].score:g})")
    if skipped:
        print(f"\nSkipped {len(skipped)} invalid record(s):")
        for reason in skipped:
            print(f"  - {reason}")
    print(f"\nChart saved to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
