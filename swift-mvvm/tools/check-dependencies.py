"""Finds injected dependencies that nothing uses.

Usage: python3 -I check-dependencies.py <file or folder>...

For every `.swift` file (`.build` skipped), takes each property declared under `@Dependency(…)` and prints it
when its name is used nowhere else: in its file for a `private` one, in its module (the folder under
`Sources/` or `Tests/`, or the file's folder) for the others. An injected client nothing calls is usually a step
that was dropped — "My lists" injected `navigationClient` and never removed a deleted list's screen
(`mistakes.md`). Exits non-zero when one is found.
"""
import pathlib
import re
import sys

DEPENDENCY = re.compile(
    r"@Dependency\([^)]*\)\s*((?:(?:private|fileprivate|internal|public|nonisolated)(?:\(set\))?\s+)*)var\s+(\w+)"
)
COMMENT = re.compile(r"//[^\n]*")


def swift_files(paths: list[str]) -> list[pathlib.Path]:
    files = []
    for path in map(pathlib.Path, paths):
        found = sorted(path.rglob("*.swift")) if path.is_dir() else [path]
        files += [file for file in found if ".build" not in file.parts]
    return files


def code(file: pathlib.Path) -> str:
    return COMMENT.sub("", file.read_text(errors="ignore"))


def module_folder(file: pathlib.Path) -> pathlib.Path:
    for folder in file.parents:
        if folder.parent.name in ("Sources", "Tests"):
            return folder
    return file.parent


def uses(name: str, text: str) -> int:
    # The key path (`\.navigationClient`) often has the same name: it isn't a use.
    return len(re.findall(rf"(?<!\\\.)\b{re.escape(name)}\b", text))


unused = 0
for file in swift_files(sys.argv[1:]):
    text = code(file)
    for match in DEPENDENCY.finditer(text):
        modifiers, name = match.group(1), match.group(2)
        count = uses(name, text)
        if "private" not in modifiers:
            others = [other for other in module_folder(file).rglob("*.swift") if other != file]
            count += sum(uses(name, code(other)) for other in others)
        if count == 1:
            line = text.count("\n", 0, match.start(2)) + 1
            unused += 1
            print(f"{file}:{line}: `{name}` is injected and never used")
sys.exit(1 if unused else 0)
