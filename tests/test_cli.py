import csv
import tempfile
import unittest
from pathlib import Path

from reposcope.cli import FUNCTION_FIELDS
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


if __name__ == "__main__":
    unittest.main()
