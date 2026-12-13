"""Collect and summarize Git commit history."""

from __future__ import annotations

import os
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

COMMIT_FIELDS = [
    "commit_hash",
    "authored_at",
    "author_name",
    "author_email",
    "message",
    "file_path",
    "insertions",
    "deletions",
]

HISTORY_RECORD_SEPARATOR = "\x1e"
HISTORY_FIELD_SEPARATOR = "\x1f"
MONTH_PATTERN = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _as_int(value: object) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _configure_git_executable() -> str | None:
    """Help GitPython find common Windows Git installations."""
    discovered = shutil.which("git")
    if discovered:
        return discovered

    candidates = [
        Path(os.environ.get("ProgramFiles", "C:/Program Files"))
        / "Microsoft Visual Studio/2022/Community/Common7/IDE"
        / "CommonExtensions/Microsoft/TeamFoundation/Team Explorer/Git/cmd/git.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Git/cmd/git.exe",
        Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/cmd/git.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            os.environ["GIT_PYTHON_GIT_EXECUTABLE"] = str(candidate)
            return str(candidate)
    return None


def normalize_month(value: str | None, option_name: str) -> str | None:
    """Validate an optional YYYY-MM value and return its normalized form."""
    if value is None:
        return None
    normalized = value.strip()
    if not MONTH_PATTERN.fullmatch(normalized):
        raise ValueError(f"{option_name} 必须是 YYYY-MM 格式，例如 2023-01")
    return normalized


def validate_month_range(
    since: str | None, until: str | None
) -> tuple[str | None, str | None]:
    """Validate and order a pair of inclusive month boundaries."""
    normalized_since = normalize_month(since, "--since")
    normalized_until = normalize_month(until, "--until")
    if normalized_since and normalized_until and normalized_since > normalized_until:
        raise ValueError("--since 不能晚于 --until")
    return normalized_since, normalized_until


def filter_history_by_month(
    rows: list[dict[str, Any]],
    since: str | None = None,
    until: str | None = None,
) -> list[dict[str, Any]]:
    """Keep rows whose authored month is inside the inclusive range."""
    normalized_since, normalized_until = validate_month_range(since, until)
    filtered: list[dict[str, Any]] = []
    for row in rows:
        authored_month = str(row["authored_at"])[:7]
        if normalized_since and authored_month < normalized_since:
            continue
        if normalized_until and authored_month > normalized_until:
            continue
        filtered.append(row)
    return filtered


def parse_history_log(output: str) -> list[dict[str, Any]]:
    """Parse one `git log --numstat` output into file-level commit rows."""
    rows: list[dict[str, Any]] = []
    current_commit: dict[str, str] | None = None

    for line in output.split("\n"):
        line = line.rstrip("\r")
        if line.startswith(HISTORY_RECORD_SEPARATOR):
            fields = line[1:].split(HISTORY_FIELD_SEPARATOR, maxsplit=4)
            if len(fields) != 5:
                current_commit = None
                continue
            commit_hash, authored_at, author_name, author_email, message = fields
            current_commit = {
                "commit_hash": commit_hash[:12],
                "authored_at": authored_at,
                "author_name": author_name,
                "author_email": author_email,
                "message": message.strip(),
            }
            continue

        if current_commit is None or not line.strip():
            continue
        fields = line.split("\t", maxsplit=2)
        if len(fields) != 3:
            continue
        insertions, deletions, file_path = fields
        rows.append(
            {
                **current_commit,
                "file_path": file_path,
                "insertions": _as_int(insertions),
                "deletions": _as_int(deletions),
            }
        )
    return rows


def collect_history(repo_path: str | Path) -> list[dict[str, Any]]:
    """Return one row for every file changed by every reachable commit."""
    git_executable = _configure_git_executable()
    if git_executable is None:
        raise RuntimeError("找不到 git 命令，请安装 Git 并加入 PATH")

    try:
        import git
    except ModuleNotFoundError as exc:
        raise RuntimeError("缺少 GitPython，请先执行 pip install -e .") from exc

    path = Path(repo_path).expanduser().resolve()
    if not path.exists():
        raise ValueError(f"仓库路径不存在：{path}")

    try:
        repo = git.Repo(path)
    except (git.InvalidGitRepositoryError, git.NoSuchPathError) as exc:
        raise ValueError(f"不是有效的 Git 仓库：{path}") from exc

    if not repo.head.is_valid():
        raise ValueError(f"仓库还没有提交：{path}")

    format_string = (
        f"{HISTORY_RECORD_SEPARATOR}%H"
        f"{HISTORY_FIELD_SEPARATOR}%aI"
        f"{HISTORY_FIELD_SEPARATOR}%an"
        f"{HISTORY_FIELD_SEPARATOR}%ae"
        f"{HISTORY_FIELD_SEPARATOR}%s"
    )
    output = repo.git.log(
        "--no-color",
        "--numstat",
        "--encoding=UTF-8",
        f"--format={format_string}",
        "HEAD",
    )
    rows = parse_history_log(output)

    return sorted(rows, key=lambda row: (str(row["authored_at"]), str(row["commit_hash"])))


def summarize_history(
    rows: list[dict[str, Any]], top_n: int = 20
) -> dict[str, Any]:
    """Aggregate file rows into report-friendly statistics."""
    commits: dict[str, dict[str, Any]] = {}
    files: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"commits": set(), "insertions": 0, "deletions": 0}
    )
    authors: dict[str, dict[str, Any]] = defaultdict(lambda: {"commits": set(), "name": ""})

    for row in rows:
        commit_hash = str(row["commit_hash"])
        authored_at = str(row["authored_at"])
        authored_date = authored_at[:10]
        author_email = str(row["author_email"])
        file_path = str(row["file_path"])

        commits.setdefault(
            commit_hash,
            {
                "commit_hash": commit_hash,
                "authored_date": authored_date,
            },
        )
        files[file_path]["commits"].add(commit_hash)
        files[file_path]["insertions"] += _as_int(row["insertions"])
        files[file_path]["deletions"] += _as_int(row["deletions"])

        authors[author_email]["commits"].add(commit_hash)
        authors[author_email]["name"] = str(row["author_name"])

    monthly_commits = Counter(commit["authored_date"][:7] for commit in commits.values())
    top_files = [
        {
            "path": path,
            "commits": len(values["commits"]),
            "insertions": values["insertions"],
            "deletions": values["deletions"],
        }
        for path, values in files.items()
    ]
    top_files.sort(
        key=lambda item: (-item["commits"], -(item["insertions"] + item["deletions"]), item["path"])
    )

    author_rows = [
        {
            "email": email,
            "name": values["name"],
            "commits": len(values["commits"]),
        }
        for email, values in authors.items()
    ]
    author_rows.sort(key=lambda item: (-item["commits"], item["email"]))

    dates = sorted(commit["authored_date"] for commit in commits.values())
    return {
        "repository": {
            "first_commit_date": dates[0] if dates else None,
            "last_commit_date": dates[-1] if dates else None,
            "commit_count": len(commits),
            "changed_file_occurrences": len(rows),
            "unique_files": len(files),
            "author_count": len(authors),
        },
        "monthly_commits": dict(sorted(monthly_commits.items())),
        "top_files": top_files[:top_n],
        "top_authors": author_rows[:top_n],
    }
