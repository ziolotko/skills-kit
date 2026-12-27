"""Checks `score.py` on a made-up run. Usage: python3 -I test_score.py"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

SCORE = pathlib.Path(__file__).resolve().parent / "score.py"

FINDINGS = """
### SWIFTUI-1 [must] The deleted list's screen stays
- where: `.claude/review/.scope/cases/01/Lists.swift:11`
- backed by: `mvvm.md → Navigation`
- suggestion: `removeFromStack(.wishlist(list.id))`, see `cases/01/Lists.swift:30`

### STRUCTURE-1 [consider] The price ignores the view's locale
- where: `cases/02/price.go:9-10`

### STRUCTURE-2 [should] The price is logged twice
- where: `cases/02/price.go:1,40-41`

### STRUCTURE-3 [should] Something on a clean case
- where: `cases/03/Lists.swift:12`
  `cases/03/Lists.swift:20`
"""


def answer(file: str, severity: str) -> dict:
    return {"file": file, "anchor": "line 10;", "severity": severity, "what": "it"}


ANSWERS = {
    "01": [answer("Lists.swift", "must")],
    "02": [answer("price.go", "must")],
    "03": [],
    "04": [answer("Lists.swift", "should")],
}
FILES = {"01": "Lists.swift", "02": "price.go", "03": "Lists.swift", "04": "Lists.swift"}


class ScoreTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        evals = pathlib.Path(folder.name)
        (evals / "answers.json").write_text(json.dumps(ANSWERS))
        for case, file in FILES.items():
            (evals / "cases" / case).mkdir(parents=True)
            (evals / "cases" / case / file).write_text("".join(f"line {number};\n" for number in range(1, 51)))
        self.run_folder = evals / "results" / "one"
        self.run_folder.mkdir(parents=True)

    def score(self) -> "subprocess.CompletedProcess[str]":
        return subprocess.run([sys.executable, "-I", str(SCORE), str(self.run_folder)], capture_output=True, text=True)

    def test_outcomes(self) -> None:
        (self.run_folder / "findings.md").write_text(FINDINGS)
        run = self.score()
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads((self.run_folder / "score.json").read_text())["final"]
        cases, totals = result["cases"], result["totals"]
        self.assertEqual(cases["01"]["answers"][0]["outcome"], "found")
        self.assertTrue(cases["01"]["answers"][0]["same severity"])
        # A location outside the `- where:` field doesn't count.
        self.assertEqual(cases["01"]["extra"], [])
        self.assertEqual(cases["02"]["answers"][0]["outcome"], "downgraded")
        # Each place of a `:1,40-41` list counts; neither is near the answer.
        self.assertEqual(cases["02"]["extra"], ["STRUCTURE-2"])
        self.assertEqual(cases["03"]["extra"], ["STRUCTURE-3"])
        self.assertEqual(cases["04"]["answers"][0]["outcome"], "missed")
        self.assertEqual((totals["found"], totals["downgraded"], totals["missed"], totals["extra"]), (1, 1, 1, 2))
        self.assertEqual(totals["false alarms on clean cases"], 1)

    def test_some_cases_only(self) -> None:
        (self.run_folder / "findings.md").write_text(FINDINGS)
        (self.run_folder / "cases.txt").write_text("01\n")
        self.assertEqual(self.score().returncode, 0)
        result = json.loads((self.run_folder / "score.json").read_text())["final"]
        self.assertEqual(list(result["cases"]), ["01"])

    def test_a_run_without_findings_keeps_its_score(self) -> None:
        (self.run_folder / "score.json").write_text("{}")
        run = self.score()
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Nothing to score", run.stderr)
        self.assertEqual((self.run_folder / "score.json").read_text(), "{}")


if __name__ == "__main__":
    unittest.main()
