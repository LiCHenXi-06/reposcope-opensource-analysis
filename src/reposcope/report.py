"""Write analysis data in student-friendly formats."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Iterable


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
    repository = summary["repository"]
    lines = [
        "# RepoScope 分析摘要",
        "",
        "> 本文件由程序自动生成，论文中请补充研究问题、方法说明和结果解释。",
        "",
        "## 基本信息",
        "",
        f"- 产生文件变更的提交数：{repository['commit_count']}",
        f"- 作者数：{repository['author_count']}",
        f"- 涉及文件数：{repository['unique_files']}",
        f"- 最早提交日期：{repository['first_commit_date'] or '无'}",
        f"- 最近提交日期：{repository['last_commit_date'] or '无'}",
        "",
        "## 维护热点 Top 10",
        "",
        "| 排名 | 文件 | 提交次数 | 新增行 | 删除行 | 最大复杂度 | 分数 |",
        "|---:|---|---:|---:|---:|---:|---:|",
    ]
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
