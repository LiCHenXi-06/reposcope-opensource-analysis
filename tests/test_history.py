import unittest

from reposcope.history import (
    filter_history_by_month,
    parse_history_log,
    summarize_history,
    validate_month_range,
)
from reposcope.hotspots import rank_hotspots


def make_row(commit, date, path, insertions=1, deletions=0):
    return {
        "commit_hash": commit,
        "authored_at": f"{date}T10:00:00+08:00",
        "author_name": "Alice",
        "author_email": "alice@example.com",
        "message": "change",
        "file_path": path,
        "insertions": insertions,
        "deletions": deletions,
    }


class HistoryTests(unittest.TestCase):
    def test_filter_history_uses_inclusive_month_boundaries(self):
        rows = [
            make_row("a", "2022-12-31", "src/old.py"),
            make_row("b", "2023-01-01", "src/start.py"),
            make_row("c", "2023-06-15", "src/middle.py"),
            make_row("d", "2023-12-31", "src/end.py"),
            make_row("e", "2024-01-01", "src/new.py"),
        ]

        filtered = filter_history_by_month(rows, since="2023-01", until="2023-12")

        self.assertEqual(
            [row["commit_hash"] for row in filtered],
            ["b", "c", "d"],
        )

    def test_month_range_rejects_invalid_values_and_reversed_order(self):
        with self.assertRaisesRegex(ValueError, "YYYY-MM"):
            validate_month_range("2023-13", None)
        with self.assertRaisesRegex(ValueError, "YYYY-MM"):
            validate_month_range("2023/01", None)
        with self.assertRaisesRegex(ValueError, "--since"):
            validate_month_range("2024-01", "2023-12")

    def test_parse_git_log_numstat_output(self):
        output = "\n".join(
            [
                "\x1eabc123def456\x1f2026-01-01T10:00:00+08:00\x1fAlice\x1falice@example.com\x1fchange",
                "",
                "5\t2\tsrc/core.py",
                "-\t-\tassets/logo.png",
                "",
                "\x1e9876543210ab\x1f2026-02-01T10:00:00+08:00\x1fBob\x1fbob@example.com\x1fsecond",
                "",
                "1\t0\tdocs/readme.md",
            ]
        )

        rows = parse_history_log(output)

        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["commit_hash"], "abc123def456")
        self.assertEqual(rows[0]["insertions"], 5)
        self.assertEqual(rows[1]["insertions"], 0)
        self.assertEqual(rows[2]["author_name"], "Bob")

    def test_summary_counts_unique_commits_and_files(self):
        rows = [
            make_row("a", "2026-01-01", "src/core.py"),
            make_row("a", "2026-01-01", "tests/test_core.py"),
            make_row("b", "2026-02-01", "src/core.py"),
        ]

        summary = summarize_history(rows)

        self.assertEqual(summary["repository"]["commit_count"], 2)
        self.assertEqual(summary["repository"]["unique_files"], 2)
        self.assertEqual(summary["monthly_commits"], {"2026-01": 1, "2026-02": 1})
        self.assertEqual(summary["top_files"][0]["path"], "src/core.py")
        self.assertEqual(summary["top_files"][0]["commits"], 2)

    def test_hotspot_combines_history_and_complexity(self):
        rows = [
            make_row("a", "2026-01-01", "src/core.py"),
            make_row("b", "2026-01-02", "src/core.py"),
            make_row("c", "2026-01-03", "docs/readme.py"),
        ]
        files = [
            {"path": "src/core.py", "max_complexity": 9},
            {"path": "docs/readme.py", "max_complexity": 1},
        ]

        ranked = rank_hotspots(rows, files)

        self.assertEqual(ranked[0]["path"], "src/core.py")
        self.assertEqual(ranked[0]["score"], 29)

    def test_hotspot_matches_legacy_path_after_src_move(self):
        rows = [make_row("a", "2026-01-01", "requests/models.py")]
        files = [{"path": "src/requests/models.py", "max_complexity": 12}]

        ranked = rank_hotspots(rows, files)

        self.assertEqual(ranked[0]["max_complexity"], 12)
        self.assertEqual(ranked[0]["score"], 22)


if __name__ == "__main__":
    unittest.main()
