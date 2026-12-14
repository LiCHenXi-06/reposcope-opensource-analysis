import csv
import subprocess
import tempfile
import unittest
from pathlib import Path

from reposcope.cli import FUNCTION_FIELDS, run_analysis
from reposcope.report import write_csv


class FunctionCsvSchemaTests(unittest.TestCase):
    def test_function_csv_exports_risk_fields(self):
        row = {
            "path": "src/example.py",
            "function": "risky",
            "line": 10,
            "end_line": 120,
            "loc": 111,
            "arg_count": 2,
            "complexity": 18,
            "risk_score": 65,
            "risk_level": "high",
        }

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "functions.csv"
            write_csv(output, [row], FUNCTION_FIELDS)
            with output.open(encoding="utf-8-sig", newline="") as csv_file:
                reader = csv.DictReader(csv_file)
                header = reader.fieldnames or []
                exported = next(reader)

        self.assertIn("risk_score", header)
        self.assertIn("risk_level", header)
        self.assertEqual(exported["risk_score"], "65")
        self.assertEqual(exported["risk_level"], "high")

    def test_run_analysis_sorts_functions_by_risk(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory) / "sample-repo"
            repository.mkdir()
            long_function = ["def long_but_simple(value):", *["    value += 1"] * 90]
            long_function += ["    return value", ""]
            short_function = ["def short_but_complex(value):"]
            for threshold in range(8):
                short_function += [
                    f"    if value > {threshold}:",
                    f"        return {threshold}",
                ]
            short_function += ["    return 0", ""]
            (repository / "sample.py").write_text(
                "\n".join(long_function + short_function), encoding="utf-8"
            )
            self._git(repository, "init")
            self._git(repository, "add", "sample.py")
            self._git(
                repository,
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.com",
                "commit",
                "-m",
                "init",
            )

            output = Path(directory) / "out"
            run_analysis(repository, output, top_n=5)

            with (output / "functions.csv").open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual(
            [row["function"] for row in rows], ["long_but_simple", "short_but_complex"]
        )
        self.assertEqual(rows[0]["risk_level"], "high")
        self.assertEqual(rows[1]["risk_level"], "medium")

    @staticmethod
    def _git(repository: Path, *args: str) -> None:
        subprocess.run(["git", *args], cwd=repository, check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
