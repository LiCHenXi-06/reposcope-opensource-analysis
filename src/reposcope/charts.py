"""Generate report-ready charts."""

from __future__ import annotations

import os
from collections import Counter
from pathlib import Path
from typing import Any


def select_top_authors(
    summary: dict[str, Any], limit: int = 10
) -> list[dict[str, Any]]:
    """Return authors ordered by commit count for charting."""
    if limit <= 0:
        return []

    authors: list[dict[str, Any]] = []
    for row in summary.get("top_authors") or []:
        if not isinstance(row, dict):
            continue
        try:
            commits = int(row.get("commits", 0))
        except (TypeError, ValueError):
            continue
        name = str(row.get("name") or "").strip()
        email = str(row.get("email") or "").strip()
        authors.append(
            {
                "name": name,
                "email": email,
                "commits": commits,
                "label": name or email or "Unknown author",
            }
        )

    authors.sort(
        key=lambda row: (
            -row["commits"],
            row["label"].casefold(),
            row["email"].casefold(),
        )
    )
    selected = authors[:limit]

    label_counts = Counter(row["label"] for row in selected)
    for row in selected:
        if (
            label_counts[row["label"]] > 1
            and row["email"]
            and row["email"] not in row["label"]
        ):
            row["label"] = f"{row['label']} ({row['email']})"
    return selected


def render_charts(
    summary: dict[str, Any],
    output_dir: str | Path,
    function_rows: list[dict[str, Any]] | None = None,
) -> list[Path]:
    """Render history and code-quality charts as PNG files."""
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    matplotlib_cache = output_path / ".matplotlib-cache"
    matplotlib_cache.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(matplotlib_cache))

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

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

    authors = select_top_authors(summary, limit=10)
    authors_path = output_path / "top_authors.png"
    figure, axis = plt.subplots(figsize=(10, 6))
    if authors:
        labels = [row["label"] for row in reversed(authors)]
        values = [row["commits"] for row in reversed(authors)]
        positions = list(range(len(authors)))
        axis.barh(positions, values)
        axis.set_yticks(positions)
        axis.set_yticklabels(labels)
        axis.set_title("Top 10 authors by commit count")
        axis.set_xlabel("Commits")
        axis.set_ylabel("Author")
        axis.grid(axis="x", linewidth=0.5, alpha=0.35)
        axis.set_axisbelow(True)
        value_offset = max(max(values) * 0.01, 0.2)
        for position, value in zip(positions, values, strict=True):
            axis.text(
                value + value_offset,
                position,
                str(value),
                va="center",
                fontsize=8,
            )
        axis.set_xlim(0, max(values) * 1.15 if max(values) else 1)
    else:
        axis.text(0.5, 0.5, "No author data", ha="center", va="center")
        axis.set_axis_off()
    figure.tight_layout()
    figure.savefig(authors_path, dpi=180)
    plt.close(figure)
    generated.append(authors_path)

    complexity_path = output_path / "function_complexity.png"
    figure, axis = plt.subplots(figsize=(10, 5.5))
    complexity_values: list[int] = []
    for row in function_rows or []:
        if not isinstance(row, dict):
            continue
        try:
            complexity = int(row.get("complexity", 0))
        except (TypeError, ValueError):
            continue
        if complexity > 0:
            complexity_values.append(complexity)

    if complexity_values:
        complexity_values.sort()
        minimum = complexity_values[0]
        maximum = complexity_values[-1]
        if minimum == maximum:
            bin_count = 1
        else:
            bin_count = min(20, max(6, maximum - minimum + 1))
        axis.hist(
            complexity_values,
            bins=bin_count,
            edgecolor="white",
            linewidth=0.6,
        )
        axis.set_title("Distribution of function cyclomatic complexity")
        axis.set_xlabel("Cyclomatic complexity")
        axis.set_ylabel("Function count")
        axis.xaxis.set_major_locator(MaxNLocator(integer=True))
        axis.grid(axis="y", linewidth=0.5, alpha=0.35)
        axis.set_axisbelow(True)
    else:
        axis.text(0.5, 0.5, "No function complexity data", ha="center", va="center")
        axis.set_axis_off()
    figure.tight_layout()
    figure.savefig(complexity_path, dpi=180)
    plt.close(figure)
    generated.append(complexity_path)
    return generated
