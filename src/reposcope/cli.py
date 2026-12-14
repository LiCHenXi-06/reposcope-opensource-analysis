"""Command-line interface for RepoScope."""

from __future__ import annotations

import argparse
from pathlib import Path

from reposcope.charts import render_charts
from reposcope.history import (
    COMMIT_FIELDS,
    collect_history,
    filter_history_by_month,
    summarize_history,
    validate_month_range,
)
from reposcope.hotspots import rank_hotspots
from reposcope.report import (
    write_csv,
    write_markdown_summary,
    write_summary_json,
)
from reposcope.static import analyze_repository, rank_risky_functions

FUNCTION_FIELDS = [
    "path",
    "function",
    "line",
    "end_line",
    "loc",
    "arg_count",
    "complexity",
    "risk_score",
    "risk_level",
]
FILE_FIELDS = [
    "path",
    "physical_lines",
    "function_count",
    "class_count",
    "max_complexity",
    "parse_error",
]
HOTSPOT_FIELDS = [
    "path",
    "commits",
    "insertions",
    "deletions",
    "max_complexity",
    "score",
]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reposcope",
        description="Analyze Git history and Python code quality.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze = subparsers.add_parser("analyze", help="Analyze a local Git repository.")
    analyze.add_argument("repository", help="Path to a local Git repository.")
    analyze.add_argument(
        "-o",
        "--output",
        default="results",
        help="Output directory (default: results).",
    )
    analyze.add_argument(
        "--top",
        type=int,
        default=20,
        help="Number of top files and authors to include (default: 20).",
    )
    analyze.add_argument(
        "--since",
        metavar="YYYY-MM",
        help="Only include commits from this month onward (inclusive).",
    )
    analyze.add_argument(
        "--until",
        metavar="YYYY-MM",
        help="Only include commits through this month (inclusive).",
    )
    return parser


def run_analysis(
    repository: str | Path,
    output: str | Path,
    top_n: int = 20,
    since: str | None = None,
    until: str | None = None,
) -> Path:
    if top_n <= 0:
        raise ValueError("--top 必须是正整数")

    normalized_since, normalized_until = validate_month_range(since, until)
    repository_path = Path(repository).expanduser().resolve()
    output_path = Path(output).expanduser().resolve()
    output_path.mkdir(parents=True, exist_ok=True)

    commit_rows = filter_history_by_month(
        collect_history(repository_path),
        since=normalized_since,
        until=normalized_until,
    )
    function_rows, file_rows = analyze_repository(repository_path)
    function_rows = rank_risky_functions(function_rows)
    summary = summarize_history(commit_rows, top_n=top_n)
    hotspots = rank_hotspots(commit_rows, file_rows, limit=top_n)

    write_csv(output_path / "commits.csv", commit_rows, COMMIT_FIELDS)
    write_csv(output_path / "functions.csv", function_rows, FUNCTION_FIELDS)
    write_csv(output_path / "files.csv", file_rows, FILE_FIELDS)
    write_csv(output_path / "hotspots.csv", hotspots, HOTSPOT_FIELDS)
    write_summary_json(output_path / "summary.json", summary)
    write_markdown_summary(output_path / "report.md", summary, hotspots)
    render_charts(summary, output_path, function_rows=function_rows)
    return output_path


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "analyze":
        try:
            output = run_analysis(
                args.repository,
                args.output,
                args.top,
                since=args.since,
                until=args.until,
            )
        except (RuntimeError, ValueError) as exc:
            parser.exit(2, f"错误：{exc}\n")
        print(f"分析完成，结果已写入：{output}")
        print(f"请先查看：{output / 'report.md'}")
        return 0
    parser.print_help()
    return 2
