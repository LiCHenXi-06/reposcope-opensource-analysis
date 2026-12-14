"""End-to-end tests on a disposable Git repository.

The tests build a two-commit repository in a temporary directory, run the
history collector and the full command-line flow against it, and check that
invalid inputs produce explicit errors instead of tracebacks.
"""

from __future__ import annotations

import csv
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from reposcope.cli import main
from reposcope.history import collect_history

GIT = shutil.which("git")

FIRST_APP = """def add(a, b):
    return a + b
"""

SECOND_APP = """def add(a, b):
    total = a + b
    return total
"""

FIRST_DOC = """# Demo repository
"""

SECOND_DOC = """# Demo repository

Used by the integration tests.
"""


def run_git(repository: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    assert GIT is not None
    result = subprocess.run(
        [GIT, *arguments],
        cwd=repository,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if result.returncode != 0:
        raise AssertionError(
            f"git {' '.join(arguments)} 失败（{result.returncode}）：{result.stderr.strip()}"
        )
    return result


def remove_tree(path: Path) -> None:
    """Delete a directory tree, tolerating briefly locked Git files on Windows."""
    import gc
    import time

    def handle(function, target, _error):
        Path(target).chmod(0o700)
        function(target)

    for attempt in range(5):
        gc.collect()
        try:
            shutil.rmtree(path, onerror=handle)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.3)


@unittest.skipIf(GIT is None, "找不到 git 命令，跳过集成测试")
class IntegrationTests(unittest.TestCase):
    """Reproduce the two-commit scenario described in the test plan."""

    @classmethod
    def setUpClass(cls):
        cls.workspace = Path(tempfile.mkdtemp(prefix="reposcope-it-"))
        cls.repository = cls.workspace / "demo-repo"
        cls.repository.mkdir()

        run_git(cls.repository, "init", "-b", "main")
        run_git(cls.repository, "config", "user.name", "RepoScope Test")
        run_git(cls.repository, "config", "user.email", "test@example.com")
        run_git(cls.repository, "config", "commit.gpgsign", "false")

        (cls.repository / "app.py").write_text(FIRST_APP, encoding="utf-8")
        (cls.repository / "docs.md").write_text(FIRST_DOC, encoding="utf-8")
        run_git(cls.repository, "add", ".")
        run_git(cls.repository, "commit", "-m", "first commit")

        (cls.repository / "app.py").write_text(SECOND_APP, encoding="utf-8")
        (cls.repository / "docs.md").write_text(SECOND_DOC, encoding="utf-8")
        run_git(cls.repository, "commit", "-am", "second commit")

    @classmethod
    def tearDownClass(cls):
        remove_tree(cls.workspace)

    def test_collect_history_counts_commits_files_and_lines(self):
        rows = collect_history(self.repository)

        self.assertEqual(len(rows), 4)
        self.assertEqual(
            {row["commit_hash"] for row in rows},
            {
                run_git(self.repository, "rev-parse", "HEAD~1").stdout.strip()[:12],
                run_git(self.repository, "rev-parse", "HEAD").stdout.strip()[:12],
            },
        )

        by_path = {}
        for row in rows:
            entry = by_path.setdefault(row["file_path"], {"commits": 0, "insertions": 0, "deletions": 0})
            entry["commits"] += 1
            entry["insertions"] += row["insertions"]
            entry["deletions"] += row["deletions"]

        self.assertEqual(sorted(by_path), ["app.py", "docs.md"])
        self.assertEqual(by_path["app.py"], {"commits": 2, "insertions": 4, "deletions": 1})
        self.assertEqual(by_path["docs.md"], {"commits": 2, "insertions": 3, "deletions": 0})

    def test_cli_writes_every_expected_output(self):
        output = self.workspace / "cli-output"

        with redirect_stdout(StringIO()) as stdout:
            exit_code = main(["analyze", str(self.repository), "--output", str(output)])

        self.assertEqual(exit_code, 0)
        self.assertIn("分析完成", stdout.getvalue())

        for name in (
            "commits.csv",
            "files.csv",
            "functions.csv",
            "hotspots.csv",
            "summary.json",
            "report.md",
            "monthly_commits.png",
            "top_changed_files.png",
            "top_authors.png",
            "function_complexity.png",
        ):
            self.assertTrue((output / name).is_file(), f"缺少输出文件：{name}")

        summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
        self.assertEqual(summary["repository"]["commit_count"], 2)
        self.assertEqual(summary["repository"]["unique_files"], 2)
        self.assertEqual(summary["repository"]["changed_file_occurrences"], 4)

        with (output / "hotspots.csv").open(encoding="utf-8-sig", newline="") as csv_file:
            hotspots = {row["path"]: row for row in csv.DictReader(csv_file)}
        self.assertEqual(hotspots["app.py"]["commits"], "2")
        self.assertGreaterEqual(int(hotspots["app.py"]["max_complexity"]), 1)
        self.assertEqual(int(hotspots["app.py"]["score"]), 20 + int(hotspots["app.py"]["max_complexity"]))

    def test_missing_path_reports_clear_error(self):
        missing = self.workspace / "does-not-exist"

        with self.assertRaisesRegex(ValueError, "仓库路径不存在"):
            collect_history(missing)

        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as context:
            main(["analyze", str(missing), "--output", str(self.workspace / "missing-output")])

        self.assertEqual(context.exception.code, 2)
        self.assertIn("错误", stderr.getvalue())
        self.assertIn("不存在", stderr.getvalue())

    def test_empty_repository_reports_clear_error(self):
        empty = self.workspace / "empty-repo"
        empty.mkdir()
        run_git(empty, "init", "-b", "main")

        with self.assertRaisesRegex(ValueError, "还没有提交"):
            collect_history(empty)

        stderr = StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as context:
            main(["analyze", str(empty), "--output", str(self.workspace / "empty-output")])

        self.assertEqual(context.exception.code, 2)
        self.assertIn("还没有提交", stderr.getvalue())

    def test_directory_without_git_metadata_reports_clear_error(self):
        plain = self.workspace / "not-a-repository"
        plain.mkdir()

        with self.assertRaisesRegex(ValueError, "不是有效的 Git 仓库"):
            collect_history(plain)

    def test_temporary_directory_is_removed_after_use(self):
        with tempfile.TemporaryDirectory(prefix="reposcope-clean-") as directory:
            scratch = Path(directory) / "scratch.txt"
            scratch.write_text("temporary", encoding="utf-8")
            self.assertTrue(scratch.is_file())

        self.assertFalse(Path(directory).exists())


if __name__ == "__main__":
    unittest.main()
