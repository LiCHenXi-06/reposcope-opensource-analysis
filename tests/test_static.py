import tempfile
import unittest
from pathlib import Path

from reposcope.static import (
    HIGH_RISK_COMPLEXITY,
    HIGH_RISK_LINES,
    MEDIUM_RISK_COMPLEXITY,
    MEDIUM_RISK_LINES,
    RISK_LEVELS,
    analyze_python_file,
    classify_risk,
    rank_risky_functions,
    score_risk,
)


def make_row(
    path: str,
    function: str,
    line: int,
    complexity: int,
    loc: int,
) -> dict:
    """Build a function row the same way the analyzer does."""
    return {
        "path": path,
        "function": function,
        "line": line,
        "end_line": line + loc - 1,
        "loc": loc,
        "arg_count": 0,
        "complexity": complexity,
        "risk_score": score_risk(complexity, loc),
        "risk_level": classify_risk(complexity, loc),
    }


class StaticAnalysisTests(unittest.TestCase):
    def test_function_metrics_and_complexity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "sample.py"
            source.write_text(
                "\n".join(
                    [
                        "class Service:",
                        "    def choose(self, value):",
                        "        if value > 10 and value < 20:",
                        "            return 1",
                        "        return 0",
                        "",
                        "def simple():",
                        "    return 1",
                    ]
                ),
                encoding="utf-8",
            )

            functions, file_summary = analyze_python_file(source, root)
            by_name = {row["function"]: row for row in functions}

            self.assertEqual(file_summary["class_count"], 1)
            self.assertEqual(file_summary["function_count"], 2)
            self.assertEqual(by_name["Service.choose"]["complexity"], 3)
            self.assertEqual(by_name["simple"]["complexity"], 1)

    def test_syntax_error_is_reported_without_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "broken.py"
            source.write_text("def broken(:\n    pass\n", encoding="utf-8")

            functions, file_summary = analyze_python_file(source, root)

            self.assertEqual(functions, [])
            self.assertTrue(file_summary["parse_error"])

    def test_function_rows_carry_risk_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "risky.py"
            source.write_text(
                "\n".join(
                    [
                        "def branchy(value):",
                        "    if value > 0:",
                        "        for item in range(value):",
                        "            if item % 2:",
                        "                return item",
                        "    return 0",
                    ]
                ),
                encoding="utf-8",
            )

            functions, _ = analyze_python_file(source, root)
            row = functions[0]

            self.assertEqual(row["risk_score"], score_risk(row["complexity"], row["loc"]))
            self.assertEqual(row["risk_level"], classify_risk(row["complexity"], row["loc"]))
            self.assertIn(row["risk_level"], RISK_LEVELS)


class RiskScoreTests(unittest.TestCase):
    def test_score_uses_complexity_weight_and_line_divisor(self):
        self.assertEqual(score_risk(1, 9), 3)
        self.assertEqual(score_risk(3, 25), 11)
        self.assertEqual(score_risk(15, 80), 53)

    def test_high_boundary_by_complexity(self):
        self.assertEqual(classify_risk(HIGH_RISK_COMPLEXITY, 10), "high")
        self.assertEqual(classify_risk(HIGH_RISK_COMPLEXITY - 1, 10), "medium")

    def test_high_boundary_by_length(self):
        self.assertEqual(classify_risk(1, HIGH_RISK_LINES), "high")
        self.assertEqual(classify_risk(1, HIGH_RISK_LINES - 1), "medium")

    def test_medium_boundary_by_complexity(self):
        self.assertEqual(classify_risk(MEDIUM_RISK_COMPLEXITY, 10), "medium")
        self.assertEqual(classify_risk(MEDIUM_RISK_COMPLEXITY - 1, 10), "low")

    def test_medium_boundary_by_length(self):
        self.assertEqual(classify_risk(1, MEDIUM_RISK_LINES), "medium")
        self.assertEqual(classify_risk(1, MEDIUM_RISK_LINES - 1), "low")

    def test_small_function_is_low(self):
        self.assertEqual(classify_risk(1, 1), "low")
        self.assertEqual(classify_risk(0, 0), "low")


class RankRiskyFunctionsTests(unittest.TestCase):
    def test_orders_by_score_descending(self):
        rows = [
            make_row("b.py", "small", 1, 1, 5),
            make_row("a.py", "big", 10, 20, 200),
            make_row("c.py", "middle", 3, 8, 45),
        ]

        ranked = rank_risky_functions(rows)

        self.assertEqual([row["function"] for row in ranked], ["big", "middle", "small"])
        self.assertEqual(
            [row["risk_score"] for row in ranked],
            sorted((row["risk_score"] for row in rows), reverse=True),
        )

    def test_long_low_complexity_function_outranks_short_complex_one(self):
        # The long function is only "high" because of its length, and its score is
        # lower than the medium one, so this pins the level-first ordering.
        long_function = make_row("a.py", "long_but_simple", 1, 3, 90)
        short_function = make_row("b.py", "short_but_complex", 10, 14, 57)

        ranked = rank_risky_functions([short_function, long_function])

        self.assertEqual(long_function["risk_level"], "high")
        self.assertEqual(short_function["risk_level"], "medium")
        self.assertLess(long_function["risk_score"], short_function["risk_score"])
        self.assertEqual(
            [row["function"] for row in ranked],
            ["long_but_simple", "short_but_complex"],
        )

    def test_ties_fall_back_to_complexity_then_location(self):
        # 9*3+1, 8*3+4 and 8*3+4 all score 28: the tie-breakers decide the order.
        rows = [
            make_row("z.py", "long_later", 40, 8, 45),
            make_row("z.py", "long_earlier", 10, 8, 45),
            make_row("z.py", "short_but_complex", 60, 9, 10),
            make_row("a.py", "clear_winner", 1, 20, 200),
        ]

        ranked = rank_risky_functions(rows)

        self.assertEqual(
            [row["function"] for row in ranked],
            ["clear_winner", "short_but_complex", "long_earlier", "long_later"],
        )
        self.assertEqual([row["risk_score"] for row in ranked[1:]], [28, 28, 28])

    def test_ranking_is_stable_for_identical_keys(self):
        first = make_row("a.py", "first_seen", 1, 9, 50)
        second = make_row("a.py", "second_seen", 1, 9, 50)

        ranked = rank_risky_functions([first, second])

        self.assertEqual([row["function"] for row in ranked], ["first_seen", "second_seen"])

    def test_limit_slices_without_reordering(self):
        rows = [make_row("a.py", f"f{index}", index + 1, index + 1, 10) for index in range(5)]

        limited = rank_risky_functions(rows, limit=2)

        self.assertEqual([row["function"] for row in limited], ["f4", "f3"])
        self.assertEqual(len(limited), 2)

    def test_limit_zero_and_oversized_limit(self):
        rows = [make_row("a.py", "only", 1, 2, 10)]

        self.assertEqual(rank_risky_functions(rows, limit=0), [])
        self.assertEqual(len(rank_risky_functions(rows, limit=99)), 1)

    def test_negative_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            rank_risky_functions([], limit=-1)

    def test_empty_list_returns_empty_list(self):
        self.assertEqual(rank_risky_functions([]), [])
        self.assertEqual(rank_risky_functions([], limit=5), [])

    def test_rows_without_precomputed_score_are_still_ranked(self):
        rows = [
            {"path": "a.py", "function": "low", "line": 1, "loc": 10, "complexity": 1},
            {"path": "a.py", "function": "high", "line": 30, "loc": 90, "complexity": 16},
        ]

        ranked = rank_risky_functions(rows)

        self.assertEqual([row["function"] for row in ranked], ["high", "low"])

    def test_input_order_is_not_mutated(self):
        rows = [
            make_row("a.py", "low", 1, 1, 5),
            make_row("a.py", "high", 10, 20, 200),
        ]
        original = [row["function"] for row in rows]

        rank_risky_functions(rows)

        self.assertEqual([row["function"] for row in rows], original)


if __name__ == "__main__":
    unittest.main()
