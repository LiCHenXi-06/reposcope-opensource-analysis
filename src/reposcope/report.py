"""Write analysis data in student-friendly formats."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def write_csv(path: str | Path, rows: Iterable[dict[str, Any]], fields: list[str]) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return output_path


def write_summary_json(path: str | Path, summary: dict[str, Any]) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return output_path


def write_markdown_summary(
    path: str | Path,
    summary: dict[str, Any],
    hotspots: list[dict[str, Any]],
) -> Path:
    repository = summary.get("repository", {})
    monthly_commits = summary.get("monthly_commits", {})
    peak_month = ""
    peak_commits = 0
    if monthly_commits:
        peak_month, peak_commits = max(
            monthly_commits.items(),
            key=lambda item: item[1],
        )

    author_rows = [
        row
        for row in summary.get("top_authors", [])
        if isinstance(row, dict)
    ]
    author_rows.sort(
        key=lambda row: (
            -int(row.get("commits", 0)),
            str(row.get("email") or "").casefold(),
        )
    )

    lines = [
        "# RepoScope 分析摘要",
        "",
        "> 本文件由程序自动生成，论文中请补充研究问题、方法说明和结果解释。",
        "",
        "## 基本信息",
        "",
        f"- 产生文件变更的提交数：{repository.get('commit_count', 0)}",
        f"- 作者数：{repository.get('author_count', 0)}",
        f"- 涉及文件数：{repository.get('unique_files', 0)}",
        f"- 最早提交日期：{repository.get('first_commit_date') or '无'}",
        f"- 最近提交日期：{repository.get('last_commit_date') or '无'}",
        (
            f"- 提交峰值月份：{peak_month}（{peak_commits} 次）"
            if peak_month
            else "- 提交峰值月份：无可用数据"
        ),
        "",
        "## Top 5 作者",
        "",
        "| 排名 | 作者 | 邮箱 | 提交数 |",
        "|---:|---|---|---:|",
    ]
    for index, row in enumerate(author_rows[:5], start=1):
        lines.append(
            "| {index} | {name} | {email} | {commits} |".format(
                index=index,
                name=str(row.get("name") or "未知"),
                email=str(row.get("email") or "未知"),
                commits=int(row.get("commits", 0)),
            )
        )
    if not author_rows:
        lines.append("| - | 无可用数据 | - | 0 |")

    lines.extend(
        [
            "",
            "## 数据采集范围与指标口径",
            "",
            (
                "历史数据来自当前仓库 `HEAD` 可达的提交，时间范围为 "
                f"{repository.get('first_commit_date') or '未知'} 至 "
                f"{repository.get('last_commit_date') or '未知'}。"
            ),
            (
                "提交与作者统计只纳入至少产生一条文件变更记录的提交；"
                f"共记录 {repository.get('changed_file_occurrences', 0)} 条文件变更记录。"
            ),
            (
                "函数与文件复杂度来自分析时工作区中的 Python 源码快照，"
                "圈复杂度按函数控制流分支进行近似统计。"
            ),
            "热点分数使用以下可解释启发式公式：",
            "",
            "```text",
            "score = 10 * 文件被提交修改的次数 + 当前文件最大圈复杂度",
            "```",
            "",
            "## 维护热点 Top 10",
            "",
            "| 排名 | 文件 | 提交次数 | 新增行 | 删除行 | 最大复杂度 | 分数 |",
            "|---:|---|---:|---:|---:|---:|---:|",
        ]
    )
    for index, row in enumerate(hotspots[:10], start=1):
        lines.append(
            "| {index} | `{path}` | {commits} | {insertions} | {deletions} | "
            "{max_complexity} | {score} |".format(index=index, **row)
        )
    if not hotspots:
        lines.append("| - | 无可用数据 | 0 | 0 | 0 | 0 | 0 |")

    lines.extend(
        [
            "",
            "## 讨论问题",
            "",
            "1. 高频变更文件集中在核心逻辑、测试还是文档？",
            "2. 文件变更次数高是否一定意味着代码质量差？",
            "3. 圈复杂度只衡量控制流，遗漏了哪些维护风险？",
            "4. 样本仓库的提交规范和历史长度会怎样影响结论？",
            "",
        ]
    )
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path
