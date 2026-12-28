"""Runs the linters and checks of a project, and sorts what they say by file.

A tool, in a pack's `pack.json` or the project's `kit.json`:

  "SwiftLint": {"files": ["**/*.swift"], "run": ["swiftlint", "lint", "{files}"]}

  files   globs of the files it checks; it runs only when one is in scope
  skips   optional: globs taken out of `files`
  run     the command as a list, started from the project's root without a shell. `{files}` becomes the files in
          scope, `{folders:Package.swift}` the nearest folders above them that hold a `Package.swift`, `{kit}`
          the kit's folder, and `{cache}` a folder outside it for what a tool builds
  fix     optional: the command that repairs what it can
  advice  optional: true when its findings need judgement. The verify skill shows them and doesn't fail
"""
import concurrent.futures
import pathlib
import re
import subprocess

from kit import Project, matcher

FOLDERS = re.compile(r"\{folders:([^{}/]+)\}")
PATH_START = r"(?<![\w./-])"
PATH_END = r"(?![\w/-]|\.\w)"
SECONDS = 600
CACHE = pathlib.Path.home() / ".cache/skills-kit"


class Result:
    def __init__(self, name: str, count: int) -> None:
        self.name = name
        self.count = count
        self.status: "int | None" = None
        self.failure: "str | None" = None
        self.lines: "list[str]" = []
        self.problems = 0

    @property
    def summary(self) -> str:
        if self.failure:
            return f"DIDN'T RUN: {self.name}: {self.failure}"
        if not self.status and not self.problems:
            return f"{self.name}: {self.count} files, clean"
        return f"{self.name}: {self.count} files, {self.problems or len(self.lines)} problems, exit {self.status}"


def holding_folders(files: "list[str]", marker: str, root: pathlib.Path) -> "list[str]":
    found = set()
    for file in files:
        for folder in pathlib.PurePosixPath(file).parents:
            if (root / folder / marker).exists():
                found.add(str(folder))
                break
    return sorted(found)


def command(template: "list[str]", files: "list[str]", project: Project) -> "list[str] | None":
    """The command with its placeholders filled in, or nothing when one of them has nothing to name."""
    filled = []
    for part in template:
        folders = FOLDERS.fullmatch(part)
        if part != "{files}" and not folders:
            filled.append(part.replace("{kit}", str(project.kit)).replace("{cache}", str(CACHE)))
            continue
        values = holding_folders(files, folders.group(1), project.root) if folders else files
        if not values:
            return None
        # A name that starts with a dash would be read as an option.
        filled += [f"./{value}" if value.startswith("-") else value for value in values]
    return filled


def run_one(name: str, filled: "list[str]", count: int, root: pathlib.Path) -> Result:
    result = Result(name, count)
    try:
        done = subprocess.run(
            filled, cwd=root, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=SECONDS
        )
    except (FileNotFoundError, PermissionError):
        result.failure = f"can't start `{filled[0]}`: is it installed?"
        return result
    except subprocess.TimeoutExpired:
        result.failure = f"stopped after {SECONDS} seconds"
        return result
    result.status = done.returncode
    output = done.stdout + ("\n" if done.stdout and not done.stdout.endswith("\n") else "") + done.stderr
    # Tools print absolute paths; macOS also spells some of them without /private.
    for prefix in sorted({str(root), str(root).replace("/private/", "/", 1)}, key=len, reverse=True):
        output = output.replace(prefix + "/", "")
    result.lines = [line.rstrip() for line in output.splitlines() if line.strip()]
    return result


def run(project: Project, scope: "list[str]", field: str = "run") -> "list[Result]":
    jobs = []
    for name, tool in project.tools().items():
        applies, skips = matcher(tool["files"]), matcher(tool.get("skips", []))
        files = [file for file in scope if applies.match(file) and not skips.match(file)]
        filled = command(tool[field], files, project) if files and field in tool else None
        if filled:
            jobs.append((name, filled, len(files), project.root))
    # Checks only read, so they run together; fixes write, so one after another.
    with concurrent.futures.ThreadPoolExecutor(max_workers=1 if field == "fix" else 4) as pool:
        return list(pool.map(lambda job: run_one(*job), jobs))


class Output:
    """What the tools said: by file, for every reader, and all of it."""

    def __init__(self, results: "list[Result]", scope: "list[str]") -> None:
        self.by_file: "list[tuple[str, str]]" = []
        self.shared: "list[str]" = []
        self.all: "list[str]" = []
        names = sorted(scope, key=len, reverse=True)
        pattern = re.compile(PATH_START + "(" + "|".join(map(re.escape, names)) + ")" + PATH_END) if names else None
        for result in results:
            about, rest = [], []
            for line in result.lines:
                match = pattern.search(line.replace("./", "")) if pattern else None
                text = f"{result.name}: {line}"
                self.all.append(text)
                if match:
                    about.append((match.group(1), text))
                else:
                    rest.append(text)
            result.problems = len(about)
            self.by_file += about
            # A failure that names no file concerns every reader; a summary under named files concerns nobody.
            if result.status and not about:
                self.shared += rest

    def for_files(self, files: "set[str]") -> "list[str]":
        return [line for file, line in self.by_file if file in files] + self.shared

    def unread(self, read: "set[str]") -> "list[str]":
        return [line for file, line in self.by_file if file not in read]


def shortened(lines: "list[str]", limit: int) -> "list[str]":
    """At most `limit` lines of each tool, then how many are left."""
    counts, kept = {}, []
    for line in lines:
        name = line.split(": ", 1)[0]
        counts[name] = counts.get(name, 0) + 1
        if counts[name] <= limit:
            kept.append(line)
    return kept + [f"{name}: and {count - limit} more in all.tools.txt" for name, count in counts.items() if count > limit]
