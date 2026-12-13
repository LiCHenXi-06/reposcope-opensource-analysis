"""Static analysis for Python source files."""

from __future__ import annotations

import ast
import os
import tokenize
from pathlib import Path
from typing import Any

IGNORED_DIRECTORIES = {
    ".git",
    ".hg",
    ".idea",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".tox",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "env",
    "node_modules",
    "venv",
}


RISK_COMPLEXITY_WEIGHT = 3
RISK_LINE_DIVISOR = 10

HIGH_RISK_COMPLEXITY = 15
HIGH_RISK_LINES = 80
MEDIUM_RISK_COMPLEXITY = 8
MEDIUM_RISK_LINES = 40

RISK_LEVELS = ("high", "medium", "low")
RISK_LEVEL_ORDER = {"high": 3, "medium": 2, "low": 1}


def score_risk(complexity: int, loc: int) -> int:
    """Return the risk score of a function: ``complexity * 3 + loc // 10``."""
    return int(complexity) * RISK_COMPLEXITY_WEIGHT + int(loc) // RISK_LINE_DIVISOR


def classify_risk(complexity: int, loc: int) -> str:
    """Map a function's complexity and physical length onto a coarse risk level."""
    if complexity >= HIGH_RISK_COMPLEXITY or loc >= HIGH_RISK_LINES:
        return "high"
    if complexity >= MEDIUM_RISK_COMPLEXITY or loc >= MEDIUM_RISK_LINES:
        return "medium"
    return "low"


def _risk_sort_key(row: dict[str, Any]) -> tuple[int, int, int, int, str, int]:
    loc = row.get("loc", 0)
    risk_level = row.get("risk_level") or classify_risk(row["complexity"], loc)
    risk_score = row.get("risk_score")
    if risk_score is None:
        risk_score = score_risk(row["complexity"], loc)
    return (
        -RISK_LEVEL_ORDER[risk_level],
        -risk_score,
        -row["complexity"],
        -loc,
        row["path"],
        row["line"],
    )


def rank_risky_functions(
    rows: list[dict[str, Any]], limit: int | None = None
) -> list[dict[str, Any]]:
    """Rank function rows from the riskiest to the safest.

    Risk level comes first (``high`` > ``medium`` > ``low``) so that the level
    shown in the report never contradicts the position in the table. Inside one
    level the order is risk score, complexity and physical length, all
    descending; path and start line ascending keep the result reproducible.
    """
    if limit is not None and limit < 0:
        raise ValueError("limit 必须是非负整数")
    ordered = sorted(rows, key=_risk_sort_key)
    if limit is not None:
        return ordered[:limit]
    return ordered


class _FunctionComplexity(ast.NodeVisitor):
    """McCabe-style approximation for a single function."""

    def __init__(self) -> None:
        self.score = 1

    def visit_If(self, node: ast.If) -> None:
        self.score += 1
        self.generic_visit(node)

    def visit_For(self, node: ast.For) -> None:
        self.score += 1
        self.generic_visit(node)

    def visit_AsyncFor(self, node: ast.AsyncFor) -> None:
        self.score += 1
        self.generic_visit(node)

    def visit_While(self, node: ast.While) -> None:
        self.score += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.score += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        self.score += max(0, len(node.values) - 1)
        self.generic_visit(node)

    def visit_IfExp(self, node: ast.IfExp) -> None:
        self.score += 1
        self.generic_visit(node)

    def visit_Match(self, node: ast.Match) -> None:
        self.score += max(0, len(node.cases) - 1)
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        return

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        return

    def visit_Lambda(self, node: ast.Lambda) -> None:
        return


def _function_complexity(node: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    visitor = _FunctionComplexity()
    for statement in node.body:
        visitor.visit(statement)
    return visitor.score


def _walk_functions(
    node: ast.AST, scope: list[str], rows: list[dict[str, Any]], relative_path: str
) -> None:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        qualified_name = ".".join([*scope, node.name])
        line = int(node.lineno)
        end_line = int(getattr(node, "end_lineno", node.lineno))
        loc = end_line - line + 1
        complexity = _function_complexity(node)
        rows.append(
            {
                "path": relative_path,
                "function": qualified_name,
                "line": line,
                "end_line": end_line,
                "loc": loc,
                "arg_count": len(node.args.args) + len(node.args.posonlyargs),
                "complexity": complexity,
                "risk_score": score_risk(complexity, loc),
                "risk_level": classify_risk(complexity, loc),
            }
        )
        for child in node.body:
            _walk_functions(child, [*scope, node.name], rows, relative_path)
        return

    if isinstance(node, ast.ClassDef):
        for child in node.body:
            _walk_functions(child, [*scope, node.name], rows, relative_path)
        return

    for child in ast.iter_child_nodes(node):
        _walk_functions(child, scope, rows, relative_path)


def analyze_python_file(
    path: str | Path, root: str | Path | None = None
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Analyze one Python file and return function rows plus a file summary."""
    file_path = Path(path).resolve()
    root_path = Path(root).resolve() if root is not None else file_path.parent
    try:
        relative_path = file_path.relative_to(root_path).as_posix()
    except ValueError:
        relative_path = file_path.name

    summary: dict[str, Any] = {
        "path": relative_path,
        "physical_lines": 0,
        "function_count": 0,
        "class_count": 0,
        "max_complexity": 0,
        "parse_error": "",
    }

    try:
        with tokenize.open(file_path) as source_file:
            source = source_file.read()
        tree = ast.parse(source, filename=str(file_path))
    except (OSError, SyntaxError, UnicodeDecodeError) as exc:
        summary["parse_error"] = f"{type(exc).__name__}: {exc}"
        return [], summary

    summary["physical_lines"] = len(source.splitlines())
    summary["class_count"] = sum(isinstance(node, ast.ClassDef) for node in ast.walk(tree))

    rows: list[dict[str, Any]] = []
    _walk_functions(tree, [], rows, relative_path)
    summary["function_count"] = len(rows)
    summary["max_complexity"] = max((row["complexity"] for row in rows), default=0)
    return rows, summary


def analyze_repository(
    root: str | Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Analyze all Python files below a repository root."""
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise ValueError(f"源码目录不存在：{root_path}")

    function_rows: list[dict[str, Any]] = []
    file_rows: list[dict[str, Any]] = []
    python_files: list[Path] = []

    for current_dir, directory_names, file_names in os.walk(root_path):
        directory_names[:] = sorted(
            name for name in directory_names if name not in IGNORED_DIRECTORIES
        )
        for file_name in sorted(file_names):
            if file_name.endswith(".py"):
                python_files.append(Path(current_dir) / file_name)

    for python_file in python_files:
        functions, file_summary = analyze_python_file(python_file, root_path)
        function_rows.extend(functions)
        file_rows.append(file_summary)

    function_rows.sort(key=lambda row: (-row["complexity"], row["path"], row["line"]))
    file_rows.sort(key=lambda row: (-row["max_complexity"], row["path"]))
    return function_rows, file_rows
