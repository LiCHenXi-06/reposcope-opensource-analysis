#!/usr/bin/env python3
"""Run the same analysis twice and prove that the output is identical.

The check ignores where the output was written: only the content of
``summary.json``, ``hotspots.csv`` and ``functions.csv`` is compared.  It
prints ``REPRODUCIBLE: OK`` and exits with status 0 when both runs agree,
otherwise it lists every difference and exits with status 1.  An existing
``--workdir`` is never deleted: a non-empty directory is rejected with
status 2 so that a typo cannot remove user files.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

COMPARED_FILES = ("summary.json", "hotspots.csv", "functions.csv")


def run_analysis(repository: Path, output: Path, top: int) -> None:
    """Run ``reposcope analyze`` once in a separate process."""
    command = [
        sys.executable,
        "-m",
        "reposcope",
        "analyze",
        str(repository),
        "--output",
        str(output),
        "--top",
        str(top),
    ]
    completed = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if completed.returncode != 0:
        raise SystemExit(
            f"分析失败（退出码 {completed.returncode}）：\n"
            f"{completed.stdout}{completed.stderr}"
        )


def _normalize(value: Any, replacements: dict[str, str]) -> Any:
    """Replace absolute output paths so they cannot create false differences."""
    if isinstance(value, dict):
        return {key: _normalize(item, replacements) for key, item in value.items()}
    if isinstance(value, list):
        return [_normalize(item, replacements) for item in value]
    if isinstance(value, str):
        for source, target in replacements.items():
            value = value.replace(source, target)
        return value
    return value


def load_output(path: Path, replacements: dict[str, str]) -> Any:
    if path.suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
    else:
        with path.open(encoding="utf-8-sig", newline="") as csv_file:
            payload = [dict(row) for row in csv.DictReader(csv_file)]
    return _normalize(payload, replacements)


def compare(left: Any, right: Any, location: str, differences: list[str]) -> None:
    """Collect human-readable differences between two loaded outputs."""
    if type(left) is not type(right):
        differences.append(f"{location}: 类型不同 {type(left).__name__} != {type(right).__name__}")
        return
    if isinstance(left, dict):
        for key in sorted(set(left) | set(right)):
            if key not in left:
                differences.append(f"{location}.{key}: 只出现在第二次运行")
            elif key not in right:
                differences.append(f"{location}.{key}: 只出现在第一次运行")
            else:
                compare(left[key], right[key], f"{location}.{key}", differences)
        return
    if isinstance(left, list):
        if len(left) != len(right):
            differences.append(f"{location}: 行数 {len(left)} != {len(right)}")
        for index, (left_item, right_item) in enumerate(zip(left, right)):
            compare(left_item, right_item, f"{location}[{index}]", differences)
        return
    if left != right:
        differences.append(f"{location}: {left!r} != {right!r}")


def check(repository: Path, output_one: Path, output_two: Path, top: int) -> list[str]:
    """Run both analyses and return a list of differences (empty when equal)."""
    run_analysis(repository, output_one, top)
    run_analysis(repository, output_two, top)

    replacements = {
        str(output_one.resolve()): "<output>",
        str(output_two.resolve()): "<output>",
        str(repository.resolve()): "<repository>",
    }

    differences: list[str] = []
    for name in COMPARED_FILES:
        first = output_one / name
        second = output_two / name
        if not first.is_file() or not second.is_file():
            missing = "第一次" if not first.is_file() else "第二次"
            differences.append(f"{name}: {missing}运行没有生成该文件")
            print(f"[DIFF] {name}（缺少文件）")
            continue

        left = load_output(first, replacements)
        right = load_output(second, replacements)
        file_differences: list[str] = []
        compare(left, right, name, file_differences)
        if file_differences:
            differences.extend(file_differences)
            print(f"[DIFF] {name}")
        else:
            print(f"[OK]   {name}")
    return differences


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="check_reproducibility",
        description="连续运行两次分析并比较 summary.json、hotspots.csv、functions.csv。",
    )
    parser.add_argument("repository", help="待分析的本地 Git 仓库路径。")
    parser.add_argument("--top", type=int, default=20, help="每次分析保留的 Top N（默认 20）。")
    parser.add_argument(
        "--workdir",
        help="保留两次运行输出的目录（必须是不存在或空目录，脚本不会删除已有内容）；"
        "不指定时使用临时目录并在结束后删除。",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    repository = Path(args.repository).expanduser().resolve()
    if not repository.is_dir():
        print(f"错误：仓库路径不存在：{repository}", file=sys.stderr)
        return 2

    temporary: tempfile.TemporaryDirectory[str] | None = None
    if args.workdir:
        workdir = Path(args.workdir).expanduser().resolve()
        if workdir.exists():
            if not workdir.is_dir():
                print(f"错误：--workdir 不是目录：{workdir}", file=sys.stderr)
                return 2
            if any(workdir.iterdir()):
                print(
                    f"错误：--workdir 目录已存在且非空：{workdir}",
                    file=sys.stderr,
                )
                print(
                    "请换一个新的输出目录，或先自行清理该目录后再运行。",
                    file=sys.stderr,
                )
                return 2
        workdir.mkdir(parents=True, exist_ok=True)
        output_one = workdir / "run-1"
        output_two = workdir / "run-2"
    else:
        temporary = tempfile.TemporaryDirectory(prefix="reposcope-reproducibility-")
        output_one = Path(temporary.name) / "run-1"
        output_two = Path(temporary.name) / "run-2"

    print(f"仓库：{repository}")
    print(f"第一次输出：{output_one}")
    print(f"第二次输出：{output_two}")

    try:
        differences = check(repository, output_one, output_two, args.top)
    finally:
        if temporary is not None:
            temporary.cleanup()

    if differences:
        print("", file=sys.stderr)
        print(f"共发现 {len(differences)} 处差异：", file=sys.stderr)
        for difference in differences:
            print(f"  - {difference}", file=sys.stderr)
        print("REPRODUCIBLE: FAILED", file=sys.stderr)
        return 1

    print("REPRODUCIBLE: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
