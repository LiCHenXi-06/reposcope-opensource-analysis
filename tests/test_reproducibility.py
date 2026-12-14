"""Tests for the reproducibility checker itself."""

from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_reproducibility.py"
SPEC = importlib.util.spec_from_file_location("check_reproducibility", SCRIPT)
assert SPEC and SPEC.loader
checker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(checker)


class CompareTests(unittest.TestCase):
    def test_identical_payloads_have_no_differences(self):
        left = {"repository": {"commit_count": 5}, "top_files": [{"path": "a.py", "commits": 2}]}
        right = {"repository": {"commit_count": 5}, "top_files": [{"path": "a.py", "commits": 2}]}

        differences: list[str] = []
        checker.compare(left, right, "summary.json", differences)

        self.assertEqual(differences, [])

    def test_changed_number_is_reported_with_location(self):
        left = {"repository": {"commit_count": 5}}
        right = {"repository": {"commit_count": 6}}

        differences: list[str] = []
        checker.compare(left, right, "summary.json", differences)

        self.assertEqual(len(differences), 1)
        self.assertIn("summary.json.repository.commit_count", differences[0])
        self.assertIn("5", differences[0])
        self.assertIn("6", differences[0])

    def test_changed_csv_row_is_reported_with_index(self):
        left = [{"path": "a.py", "score": "7191"}]
        right = [{"path": "a.py", "score": "7181"}]

        differences: list[str] = []
        checker.compare(left, right, "hotspots.csv", differences)

        self.assertTrue(any("hotspots.csv[0].score" in item for item in differences))

    def test_missing_row_is_reported(self):
        left = [{"path": "a.py"}, {"path": "b.py"}]
        right = [{"path": "a.py"}]

        differences: list[str] = []
        checker.compare(left, right, "functions.csv", differences)

        self.assertTrue(any("行数" in item for item in differences))

    def test_output_directory_is_replaced_before_comparison(self):
        replacements = {"D:/tmp/run-1": "<output>", "D:/tmp/run-2": "<output>"}

        left = checker._normalize({"source": "D:/tmp/run-1/report.md"}, replacements)
        right = checker._normalize({"source": "D:/tmp/run-2/report.md"}, replacements)

        self.assertEqual(left, right)
        self.assertEqual(left["source"], "<output>/report.md")


class ExitStatusTests(unittest.TestCase):
    def run_main(self, differences):
        original = checker.check
        checker.check = lambda *args, **kwargs: differences
        stdout, stderr = io.StringIO(), io.StringIO()
        with tempfile.TemporaryDirectory() as directory:
            try:
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    code = checker.main([directory, "--workdir", str(Path(directory) / "work")])
            finally:
                checker.check = original
        return code, stdout.getvalue(), stderr.getvalue()

    def test_success_prints_ok_and_returns_zero(self):
        code, stdout, _ = self.run_main([])

        self.assertEqual(code, 0)
        self.assertIn("REPRODUCIBLE: OK", stdout)

    def test_difference_returns_non_zero_exit_code(self):
        code, stdout, stderr = self.run_main(["summary.json.repository.commit_count: 5 != 6"])

        self.assertEqual(code, 1)
        self.assertNotIn("REPRODUCIBLE: OK", stdout)
        self.assertIn("REPRODUCIBLE: FAILED", stderr)
        self.assertIn("1 处差异", stderr)

    def test_missing_repository_returns_two(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing"
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = checker.main([str(missing)])

        self.assertEqual(code, 2)
        self.assertIn("不存在", stderr.getvalue())

    def test_non_empty_workdir_is_refused_and_sentinel_survives(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory) / "repository"
            repository.mkdir()
            workdir = Path(directory) / "work"
            workdir.mkdir()
            sentinel = workdir / "sentinel.txt"
            sentinel.write_text("do not delete", encoding="utf-8")

            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = checker.main([str(repository), "--workdir", str(workdir)])

            self.assertEqual(code, 2)
            self.assertIn("非空", stderr.getvalue())
            self.assertTrue(sentinel.is_file(), "sentinel 文件被删除了")
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "do not delete")
            self.assertFalse((workdir / "run-1").exists())
            self.assertFalse((workdir / "run-2").exists())


if __name__ == "__main__":
    unittest.main()
