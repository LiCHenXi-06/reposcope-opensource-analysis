"""Generate report-ready charts."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


def render_charts(summary: dict[str, Any], output_dir: str | Path) -> list[Path]:
    """Render monthly commits and top changed files as PNG files."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    matplotlib_cache = output_path / ".matplotlib-cache"
    matplotlib_cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(matplotlib_cache))

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    generated: list[Path] = []

    monthly = summary.get("monthly_commits", {})
    month_path = output_path / "monthly_commits.png"
    figure, axis = plt.subplots(figsize=(11, 4.8))
    if monthly:
        months = list(monthly.keys())
        values = list(monthly.values())
        positions = list(range(len(months)))
        tick_step = max(1, len(months) // 10)
        peak_position = max(positions, key=lambda index: values[index])
        axis.plot(positions, values, marker="o", markersize=3, linewidth=1.5)
        axis.scatter(
            [peak_position],
            [values[peak_position]],
            color="tab:orange",
            zorder=3,
        )
        axis.annotate(
            f"{months[peak_position]}: {values[peak_position]}",
            (peak_position, values[peak_position]),
            xytext=(8, -24),
            textcoords="offset points",
            va="top",
        )
        axis.set_xticks(positions[::tick_step])
        axis.set_xticklabels(months[::tick_step], rotation=45, ha="right")
        axis.set_title("Monthly commit count")
        axis.set_xlabel("Month")
        axis.set_ylabel("Commits")
    else:
        axis.text(0.5, 0.5, "No commit data", ha="center", va="center")
    figure.tight_layout()
    figure.savefig(month_path, dpi=180)
    plt.close(figure)
    generated.append(month_path)

    top_files = summary.get("top_files", [])[:12]
    files_path = output_path / "top_changed_files.png"
    figure, axis = plt.subplots(figsize=(10, 5.5))
    if top_files:
        labels = [row["path"] for row in reversed(top_files)]
        values = [row["commits"] for row in reversed(top_files)]
        axis.barh(labels, values)
        axis.set_title("Files changed by the most commits")
        axis.set_xlabel("Commit count")
    else:
        axis.text(0.5, 0.5, "No file data", ha="center", va="center")
    figure.tight_layout()
    figure.savefig(files_path, dpi=180)
    plt.close(figure)
    generated.append(files_path)
    return generated
