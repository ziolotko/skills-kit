"""Scores one eval run of the review skill against `answers.json`.

Usage: python3 -I score.py <run folder> [--compare <earlier run folder>]

A run folder (`<pack>/skills/review/evals/results/<date-time>/`, next to the `cases/` and `answers.json` it is scored by) holds `findings.md` — the findings after the skeptic, in the
`principles.md` format — and, if the run kept them, `raw.md` with the reviewers' findings before it. A run of
some cases only lists them in `cases.txt`, one per line: the others aren't scored.
Each finding's `- where:` locations decide which case it belongs to (the case folder in the path) and
whether it hits an expected problem: same file, and lines that overlap the answer's span — from the line
with its `anchor` to the first line after it with `through` (the anchor line alone without one) — give or
take `TOLERANCE` lines.

Per case it counts:
- found — an expected problem hit by a `must` or `should` finding;
- downgraded — hit only by a `consider`;
- missed — not hit at all;
- extra — a `must` / `should` finding that hits nothing expected (on a clean case: a false alarm).
`consider` findings that hit nothing are only counted as noise. The scores go to `score.json` in the run
folder, so a later run can `--compare` with it. Without `findings.md` there is nothing to score: the script
says so and leaves the folder as it is.
"""
import json
import pathlib
import re
import sys

TOLERANCE = 2
HEADER = re.compile(r"^### (\S+) \[(must|should|consider)\]", re.M)
LOCATION = re.compile(r"`([^`\s]+?\.\w+):(\d+(?:-\d+)?(?:,\s*\d+(?:-\d+)?)*)`")
RANGE = re.compile(r"(\d+)(?:-(\d+))?")
FIELD = re.compile(r"^- [a-z ]+:")


def span(evals: pathlib.Path, case: str, answer: dict) -> tuple[int, int]:
    """The answer's first and last line in its case file."""
    lines = (evals / "cases" / case / answer["file"]).read_text().splitlines()
    start = next(index for index, line in enumerate(lines) if answer["anchor"] in line)
    through = answer.get("through", answer["anchor"])
    end = next(index for index in range(start, len(lines)) if through in lines[index])
    return start + 1, end + 1


def findings(evals: pathlib.Path, path: pathlib.Path) -> list[dict]:
    """Each finding: its id, severity and every (case, file, first line, last line) it points at."""
    if not path.exists():
        return []
    text = path.read_text()
    headers = list(HEADER.finditer(text))
    cases = {folder.name for folder in (evals / "cases").iterdir() if folder.is_dir()}
    result = []
    for index, header in enumerate(headers):
        end = headers[index + 1].start() if index + 1 < len(headers) else len(text)
        where = []
        in_where = False
        for line in text[header.end():end].splitlines():
            if line.startswith("- where:"):
                in_where = True
            elif FIELD.match(line):
                in_where = False
            if in_where:
                where.append(line)
        locations = []
        for match in LOCATION.finditer("\n".join(where)):
            parts = pathlib.PurePath(match.group(1)).parts
            case = next((part for part in parts if part in cases), None)
            # `:26,33-35` is two places in one file.
            for lines in RANGE.finditer(match.group(2)):
                first = int(lines.group(1))
                last = int(lines.group(2) or first)
                locations.append((case, parts[-1], first, last))
        result.append({"id": header.group(1), "severity": header.group(2), "locations": locations})
    return result


def hits(finding: dict, case: str, file: str, lines: tuple[int, int]) -> bool:
    start, end = lines
    return any(
        found_case == case and found_file == file and first <= end + TOLERANCE and last >= start - TOLERANCE
        for found_case, found_file, first, last in finding["locations"]
    )


def score(evals: pathlib.Path, reported: list[dict], answers: dict) -> dict:
    cases = {}
    for case, expected in answers.items():
        in_case = [finding for finding in reported if any(location[0] == case for location in finding["locations"])]
        used = set()
        rows = []
        for answer in expected:
            lines = span(evals, case, answer)
            matching = [index for index, finding in enumerate(in_case) if hits(finding, case, answer["file"], lines)]
            used.update(matching)
            severities = {in_case[index]["severity"] for index in matching}
            if severities & {"must", "should"}:
                outcome = "found"
            elif severities:
                outcome = "downgraded"
            else:
                outcome = "missed"
            rows.append({
                "what": answer["what"],
                "expected": answer["severity"],
                "outcome": outcome,
                "same severity": answer["severity"] in severities,
                "by": [in_case[index]["id"] for index in matching],
            })
        unmatched = [finding for index, finding in enumerate(in_case) if index not in used]
        cases[case] = {
            "clean": not expected,
            "answers": rows,
            "extra": [finding["id"] for finding in unmatched if finding["severity"] != "consider"],
            "noise": [finding["id"] for finding in unmatched if finding["severity"] == "consider"],
        }
    rows = [row for case in cases.values() for row in case["answers"]]
    totals = {
        "expected": len(rows),
        "found": sum(row["outcome"] == "found" for row in rows),
        "downgraded": sum(row["outcome"] == "downgraded" for row in rows),
        "missed": sum(row["outcome"] == "missed" for row in rows),
        "same severity": sum(row["same severity"] for row in rows),
        "extra": sum(len(case["extra"]) for case in cases.values()),
        "false alarms on clean cases": sum(len(case["extra"]) for case in cases.values() if case["clean"]),
        "noise": sum(len(case["noise"]) for case in cases.values()),
    }
    return {"cases": cases, "totals": totals}


def table(result: dict) -> str:
    lines = ["| Case | Outcome | Extra (must/should) | Noise (consider) |", "|---|---|---|---|"]
    for case, scored in result["cases"].items():
        outcome = "clean" if scored["clean"] else ", ".join(row["outcome"] for row in scored["answers"])
        extra = ", ".join(scored["extra"]) or "—"
        noise = ", ".join(scored["noise"]) or "—"
        lines.append(f"| {case} | {outcome} | {extra} | {noise} |")
    totals = result["totals"]
    lines += [
        "",
        f"Found {totals['found']} of {totals['expected']} (same severity: {totals['same severity']}), "
        f"downgraded {totals['downgraded']}, missed {totals['missed']}; "
        f"extra {totals['extra']} (false alarms on clean cases: {totals['false alarms on clean cases']}); "
        f"noise {totals['noise']}.",
    ]
    return "\n".join(lines)


def compare(current: dict, earlier: dict) -> str:
    lines = ["", "| Total | Earlier | Now |", "|---|---|---|"]
    for key, value in current["totals"].items():
        lines.append(f"| {key} | {earlier['totals'].get(key, '—')} | {value} |")
    return "\n".join(lines)


def main() -> None:
    arguments = sys.argv[1:]
    if not arguments:
        sys.exit(__doc__)
    run = pathlib.Path(arguments[0])
    if not (run / "findings.md").exists():
        sys.exit(f"Nothing to score: {run} has no findings.md. A score.json already there was left as it is.")
    evals = run.resolve().parents[1]
    if not (evals / "answers.json").is_file():
        sys.exit(f"{evals} has no answers.json: a run folder belongs in <pack>/skills/review/evals/results/")
    answers = json.loads((evals / "answers.json").read_text())
    if (run / "cases.txt").exists():
        chosen = set((run / "cases.txt").read_text().split())
        answers = {case: expected for case, expected in answers.items() if case in chosen}
    result = {"final": score(evals, findings(evals, run / "findings.md"), answers)}
    if (run / "raw.md").exists():
        result["raw"] = score(evals, findings(evals, run / "raw.md"), answers)
    (run / "score.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print("## After the skeptic\n\n" + table(result["final"]))
    if "raw" in result:
        print("\n## Before the skeptic\n\n" + table(result["raw"]))
    if "--compare" in arguments:
        earlier = json.loads((pathlib.Path(arguments[arguments.index("--compare") + 1]) / "score.json").read_text())
        print(compare(result["final"], earlier["final"]))


if __name__ == "__main__":
    main()
