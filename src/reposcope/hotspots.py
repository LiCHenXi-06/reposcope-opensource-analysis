"""Combine history and static metrics into a maintenance hotspot ranking."""

from __future__ import annotations

from collections import defaultdict
from typing import Any


def rank_hotspots(
    history_rows: list[dict[str, Any]],
    file_rows: list[dict[str, Any]],
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Rank files by commit frequency and current maximum complexity."""
    changes: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"commits": set(), "insertions": 0, "deletions": 0}
    )
    for row in history_rows:
        path = str(row["file_path"])
        changes[path]["commits"].add(str(row["commit_hash"]))
        changes[path]["insertions"] += int(row["insertions"])
        changes[path]["deletions"] += int(row["deletions"])

    static_by_path = {
        str(row["path"]): row
        for row in file_rows
    }
    static_by_legacy_path = {
        path.removeprefix("src/"): row
        for path, row in static_by_path.items()
        if path.startswith("src/")
    }

    ranked: list[dict[str, Any]] = []
    for path, change in changes.items():
        static_row = static_by_path.get(path) or static_by_legacy_path.get(path, {})
        commit_count = len(change["commits"])
        max_complexity = int(static_row.get("max_complexity", 0))
        ranked.append(
            {
                "path": path,
                "commits": commit_count,
                "insertions": change["insertions"],
                "deletions": change["deletions"],
                "max_complexity": max_complexity,
                "score": 10 * commit_count + max_complexity,
            }
        )

    ranked.sort(
        key=lambda row: (-row["score"], -row["commits"], row["path"])
    )
    return ranked[:limit] if limit is not None else ranked
