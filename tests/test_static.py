import tempfile
import unittest
from pathlib import Path

from reposcope.static import analyze_python_file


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


if __name__ == "__main__":
    unittest.main()
