"""Finds code names in rules, skills and docs that no longer exist in the code.

Usage: python3 -I check-names.py --code <folder>... --docs <file or folder>... [--known <file>]

Reads every backticked span and fenced code block of the Markdown files given after `--docs`, takes the
names that look like code (camelCase or PascalCase, at least four characters), and prints those that appear
nowhere in the `.swift` files under the `--code` folders (`.build` skipped). `--known` lists names that are
meant to be made up (examples such as `ItemsViewModel`), one per line. Exits non-zero when a name is missing.

Members too: in `viewModel.deleteFailed` the member must exist, and be something an instance has (a `var`,
`let` or `func`) — not only an enum case, which is what a flag turned into an alert case leaves behind.

A rename leaves its old name in examples: this is the check that catches it (`mistakes.md`, journal).
"""
import pathlib
import re
import sys

NAME = re.compile(r"(?<![\w/.-])[A-Za-z_][A-Za-z0-9_]{3,}")
SPAN = re.compile(r"`([^`\n]+)`")
FENCE = re.compile(r"^```[a-z]*\n(.*?)^```", re.S | re.M)
LOOKS_LIKE_CODE = re.compile(r"^(?:[a-z]+[A-Z]|[A-Z][a-z0-9]+[A-Z])")
MEMBER = re.compile(r"(?<![\w.$])([a-z][A-Za-z0-9_]*)\.([a-z][A-Za-z0-9_]{3,})")
DECLARED = re.compile(r"\b(?:var|let|func)\s+([A-Za-z_][A-Za-z0-9_]*)")
CASE = re.compile(r"\bcase\s+([A-Za-z_][A-Za-z0-9_]*)")


def arguments() -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {"--code": [], "--docs": [], "--known": []}
    current = None
    for argument in sys.argv[1:]:
        if argument in groups:
            current = argument
        elif current:
            groups[current].append(argument)
    return groups


def markdown_files(paths: list[str]) -> list[pathlib.Path]:
    files = []
    for path in map(pathlib.Path, paths):
        found = sorted(path.rglob("*.md")) if path.is_dir() else [path]
        # Eval cases and runs quote made-up and past code on purpose.
        files += [file for file in found if ".build" not in file.parts and "evals" not in file.parts]
    return files


def code_words(folders: list[str]) -> tuple[set[str], set[str], set[str]]:
    """Every word of the code, the names declared as `var` / `let` / `func`, and the enum cases."""
    words, declared, cases = set(), set(), set()
    for folder in map(pathlib.Path, folders):
        for file in folder.rglob("*.swift"):
            # The review's eval cases are made-up code, not the code docs talk about.
            if ".build" in file.parts or "evals" in file.parts:
                continue
            text = file.read_text(errors="ignore")
            # File names count too: a rule names `LiveValue.swift`, a folder `Clients/`.
            words.update(file.stem.split("+"))
            words.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))
            declared.update(DECLARED.findall(text))
            cases.update(CASE.findall(text))
    return words, declared, cases


def code_pieces(text: str) -> list[tuple[int, str]]:
    """Spans and fenced blocks, each with its offset in the file."""
    pieces = [(match.start(), match.group(1)) for match in FENCE.finditer(text)]
    outside = FENCE.sub(lambda match: "\n" * match.group(0).count("\n"), text)
    pieces += [(match.start(), match.group(1)) for match in SPAN.finditer(outside)]
    return pieces


def names(text: str) -> list[tuple[int, str]]:
    """Code-looking names with their line numbers."""
    found = []
    for offset, piece in code_pieces(text):
        for match in NAME.finditer(piece):
            name = match.group(0)
            if LOOKS_LIKE_CODE.match(name):
                line = text.count("\n", 0, offset + match.start()) + 1
                found.append((line, name))
    return found


def members(text: str) -> list[tuple[int, str, str]]:
    """`instance.member` uses whose member looks like code, with their line numbers."""
    found = []
    for offset, piece in code_pieces(text):
        for match in MEMBER.finditer(piece):
            if LOOKS_LIKE_CODE.match(match.group(2)):
                line = text.count("\n", 0, offset + match.start()) + 1
                found.append((line, match.group(1), match.group(2)))
    return found


groups = arguments()
words, declared, cases = code_words(groups["--code"])
known = set()
for file in groups["--known"]:
    known.update(line.split("#")[0].strip() for line in pathlib.Path(file).read_text().splitlines())
missing = 0
for file in markdown_files(groups["--docs"]):
    reported = set()
    for line, name in names(file.read_text()):
        if name in words or name in known or name in reported:
            continue
        reported.add(name)
        missing += 1
        print(f"{file}:{line}: `{name}` is not in the code")
    for line, receiver, member in members(file.read_text()):
        if member in known or f"{receiver}.{member}" in reported:
            continue
        if member not in words:
            problem = "is not in the code"
        elif member in cases and member not in declared:
            problem = "is only an enum case: nothing has it as a member"
        else:
            continue
        reported.add(f"{receiver}.{member}")
        missing += 1
        print(f"{file}:{line}: `{receiver}.{member}`: `{member}` {problem}")
sys.exit(1 if missing else 0)
