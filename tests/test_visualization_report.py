import tempfile
import unittest
from pathlib import Path

from reposcope.charts import render_charts, select_top_authors
from reposcope.report import write_markdown_summary


def make_summary(authors):
    return {
        "repository": {
            "commit_count": 5,
            "changed_file_occurrences": 8,
            "unique_files": 3,
            "author_count": len(authors),
            "first_commit_date": "2026-01-01",
            "last_commit_date": "2026-03-31",
        },
        "monthly_commits": {
            "2026-01": 1,
            "2026-02": 4,
            "2026-03": 0,
        },
        "top_files": [],
        "top_authors": authors,
    }


class VisualizationTests(unittest.TestCase):
    def test_top_authors_are_sorted_by_commits(self):
        summary = make_summary(
            [
                {
                    "name": "Bob",
                    "email": "bob@example.com",
                    "commits": 2,
                },
                {
                    "name": "Alice",
                    "email": "alice@example.com",
                    "commits": 5,
                },
                {
                    "name": "Carol",
                    "email": "carol@example.com",
                    "commits": 2,
                },
            ]
        )

        authors = select_top_authors(summary)

        self.assertEqual(
            [row["name"] for row in authors],
            ["Alice", "Bob", "Carol"],
        )

    def test_charts_handle_missing_authors_and_function_rows(self):
        summary = make_summary([])

        with tempfile.TemporaryDirectory() as directory:
            output_dir = Path(directory)
            generated = render_charts(summary, output_dir)

            self.assertTrue((output_dir / "top_authors.png").is_file())
            self.assertTrue((output_dir / "function_complexity.png").is_file())
            self.assertEqual(len(generated), 4)


class ReportTests(unittest.TestCase):
    def test_report_contains_peak_month_author_table_and_formula(self):
        summary = make_summary(
            [
                {
                    "name": "Alice",
                    "email": "alice@example.com",
                    "commits": 4,
                },
                {
                    "name": "Bob",
                    "email": "bob@example.com",
                    "commits": 1,
                },
            ]
        )

        with tempfile.TemporaryDirectory() as directory:
            report_path = Path(directory) / "report.md"
            write_markdown_summary(report_path, summary, [])
            report = report_path.read_text(encoding="utf-8")

        self.assertIn("提交峰值月份：2026-02（4 次）", report)
        self.assertIn("## Top 5 作者", report)
        self.assertIn("| 1 | Alice | alice@example.com | 4 |", report)
        self.assertIn("score = 10 * 文件被提交修改的次数", report)


if __name__ == "__main__":
    unittest.main()
