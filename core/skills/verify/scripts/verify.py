"""Proves that a project builds and passes its tests: linters first, then the project's own steps, one after another.

Usage, from the project's root:

  verify.py            fresh copies of the committed code when everything is committed, else the working folder
  verify.py --clean    only committed code: stops when something isn't committed

What to run is in `.claude/kit.json`:

  "verify": {
    "beside": ["../lib"],
    "steps": [
      { "name": "Tests", "run": ["make", "test", "OUT={build}"], "expects": "[1-9]\\\\d* passed", "shows": "FAIL|error:" }
    ]
  }

  gate     optional: globs of the files whose change makes this required before an agent may finish (see `gate.py`)
  beside   optional: other repositories the project reads by a relative path. They are copied to the same place
  name     what the report calls the step
  run      the command as a list, started from the project's root without a shell. `{build}` becomes a folder for
           build output that stays between runs
  expects  optional: a regular expression the output must match. A test command that found no tests ends well too
  shows    optional: a regular expression for the lines worth showing when the step fails (default: the last lines)

A step passes only when its command ended with 0 and said what it `expects`. After the first step that doesn't pass
the rest is skipped. The project's linters are the first step.

`.claude/verify/result.json` holds the result for other programs, beside the full output of every step.

Exit status: 0 passed, 1 failed, 2 something has to be put right first, 3 a step couldn't run, so nothing is proven.
"""
import argparse
import datetime
import fcntl
import hashlib
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[3] / "scripts")]
sys.dont_write_bytecode = True

import gate  # noqa: E402
import scope as scopes  # noqa: E402
import tools as project_tools  # noqa: E402
from kit import SETTINGS, KitError, Project  # noqa: E402

RESULT = "result.json"
SECONDS = 1800
SHOWN_LINES = 15
LINTERS = "Linters"
PASSED, FAILED, NOT_RUN, SKIPPED = "passed", "failed", "didn't run", "skipped"
EXITS = {PASSED: 0, FAILED: 1, NOT_RUN: 3}
STEP_FIELDS = {"name", "run", "expects", "shows"}


class Step:
    def __init__(self, name: str) -> None:
        self.name = name
        self.status = SKIPPED
        self.seconds = 0.0
        self.log: "str | None" = None
        self.said: "list[str]" = []

    def as_json(self) -> dict:
        return {"name": self.name, "status": self.status, "seconds": round(self.seconds, 1), "log": self.log, "said": self.said}


def settings_of(project: Project) -> "tuple[list[pathlib.Path], list[dict]]":
    """The repositories beside the project, and its steps."""
    where = f"{SETTINGS}: `verify`"
    content = project.settings.get("verify")
    if content is None:
        raise KitError(f"{where} is missing: it says how this project is built and tested")
    if not isinstance(content, dict) or set(content) - {"gate", "beside", "steps"}:
        raise KitError(f"{where} must be an object with `steps`, and when they are needed `beside` and `gate`")
    beside, steps = content.get("beside", []), content.get("steps")
    for field in ("beside", "gate"):
        value = content.get(field, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise KitError(f"{where}: `{field}` must be a list of strings")
    if not isinstance(steps, list) or not steps:
        raise KitError(f"{where}: `steps` must be a list with at least one step")
    for step in steps:
        if not isinstance(step, dict) or not isinstance(step.get("name"), str) or set(step) - STEP_FIELDS:
            fields = ", ".join(sorted(STEP_FIELDS))
            raise KitError(f"{where}: a step is an object with {fields}; `name` and `run` are needed")
        run = step.get("run")
        if not isinstance(run, list) or not run or not all(isinstance(part, str) for part in run):
            raise KitError(f"{where}: `run` of `{step['name']}` must be a list of strings")
        for field in ("expects", "shows"):
            try:
                re.compile(step.get(field, ""))
            except (re.error, TypeError) as error:
                raise KitError(f"{where}: `{field}` of `{step['name']}` isn't a regular expression: {error}")
    names = [step["name"] for step in steps]
    if len({*names, LINTERS}) != len(names) + 1:
        raise KitError(f"{where}: every step needs a name of its own, other than `{LINTERS}`")
    folders = [(project.root / path).resolve() for path in beside]
    for folder in folders:
        if not folder.is_dir():
            raise KitError(f"{where}: there is no {folder}")
    return folders, steps


def git(root: pathlib.Path, *arguments: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), *arguments], capture_output=True, text=True, errors="replace", env=gate.git_environment()
    )
    if done.returncode:
        raise KitError(f"git {arguments[0]} in {root}: {done.stderr.strip() or 'failed'}")
    return done.stdout


def is_repository(root: pathlib.Path) -> bool:
    """A folder inside a bigger repository isn't one: a copy of it would miss what is around it."""
    try:
        git(root, "rev-parse", "--verify", "--quiet", "HEAD")
        return pathlib.Path(git(root, "rev-parse", "--show-toplevel").strip()).resolve() == root
    except KitError:
        return False


def uncommitted(root: pathlib.Path) -> "list[str]":
    entries = git(root, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all").split("\0")
    return [entry[3:] for entry in entries if entry]


class Copies:
    """Committed code of every repository, at the same places relative to each other. Kept between runs, so that a
    build starts from what the last one left."""

    def __init__(self, place: pathlib.Path, roots: "list[pathlib.Path]") -> None:
        self.place = place
        self.common = pathlib.Path(os.path.commonpath([root.parent for root in roots]))

    def of(self, root: pathlib.Path) -> pathlib.Path:
        return self.place / root.relative_to(self.common)

    def update(self, root: pathlib.Path) -> str:
        copy = self.of(root)
        if not (copy / ".git").is_dir():
            copy.parent.mkdir(parents=True, exist_ok=True)
            git(root, "clone", "--quiet", "--no-checkout", str(root), str(copy))
        if pathlib.Path(git(copy, "rev-parse", "--show-toplevel").strip()).resolve() != copy.resolve():
            raise KitError(f"{copy} isn't a copy of its own; delete it and try again")
        git(copy, "fetch", "--quiet", str(root), "HEAD")
        git(copy, "checkout", "--quiet", "--force", "--detach", "FETCH_HEAD")
        # The copy belongs to this script: whatever an earlier build wrote into it isn't committed code.
        git(copy, "clean", "-ffdxq")
        return git(copy, "rev-parse", "HEAD").strip()


def stopped(process: "subprocess.Popen[str]") -> None:
    """Ends the command with everything it started: a build tool leaves its children running."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def run_step(step: Step, settings: dict, root: pathlib.Path, build: pathlib.Path, log: pathlib.Path) -> None:
    command = [part.replace("{build}", str(build)) for part in settings["run"]]
    with log.open("w") as output:
        try:
            process = subprocess.Popen(
                command, cwd=root, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT, start_new_session=True
            )
        except OSError as error:
            step.status, step.said = NOT_RUN, [f"can't start `{command[0]}`: {error.strerror}"]
            return
        try:
            status = process.wait(timeout=SECONDS)
        except subprocess.TimeoutExpired:
            stopped(process)
            step.status, step.said = NOT_RUN, [f"stopped after {SECONDS // 60} minutes"]
            return
        except BaseException:
            stopped(process)
            raise
    # Short paths read better, and macOS spells some folders without /private.
    text = log.read_text(errors="replace").replace(f"{root}/", "").replace(f"{str(root).replace('/private/', '/', 1)}/", "")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if status:
        shows = re.compile(settings["shows"]) if "shows" in settings else None
        chosen = list(dict.fromkeys(line for line in lines if shows.search(line))) if shows else []
        step.status = FAILED
        step.said = [f"exit status {status}", *(chosen[:SHOWN_LINES] or lines[-SHOWN_LINES:])]
    elif "expects" in settings and not re.search(settings["expects"], text):
        step.status, step.said = NOT_RUN, [f"it ended well, but its output has nothing like `{settings['expects']}`"]
    else:
        step.status = PASSED


def run_linters(step: Step, project: Project, log: pathlib.Path) -> None:
    results = project_tools.run(project, scopes.all_files(project))
    log.write_text("".join(f"{result.summary}\n" + "".join(f"  {line}\n" for line in result.lines) for result in results))
    tools = project.tools()
    advice = [result for result in results if tools[result.name].get("advice")]
    strict = [result for result in results if result not in advice]
    broken = [result for result in strict if result.failure]
    failed = [result for result in strict if result.status]
    step.status = FAILED if failed else NOT_RUN if broken else PASSED
    for result in failed:
        step.said += [f"{result.name}: {line}" for line in result.lines[:SHOWN_LINES]] or [result.summary]
    step.said += [f"{result.name}: {result.failure}" for result in broken]
    for result in advice:
        if result.failure or result.status:
            step.said.append(f"advice, {result.name}: {result.failure or f'{len(result.lines)} lines to look at'}")


def verify(project: Project, is_strict: bool) -> int:
    beside, settings = settings_of(project)
    project.tools()
    roots = [project.root, *beside]
    without_git = [root for root in roots if not is_repository(root)]
    changes = {root.name: uncommitted(root) for root in roots if root not in without_git}
    changes = {name: files for name, files in changes.items() if files}
    is_clean = not changes and not without_git
    if is_strict and not is_clean:
        named = [f"{name}: {', '.join(files[:5])}{' …' if len(files) > 5 else ''}" for name, files in changes.items()]
        named += [f"{root} isn't a git repository" for root in without_git]
        raise KitError("not everything is committed: " + "; ".join(named))

    desk = project.root / scopes.VERIFY
    desk.mkdir(parents=True, exist_ok=True)
    (desk / ".gitignore").write_text("*\n")
    # `with` would unlock before the result is written; the lock goes when the script ends.
    mark = hashlib.sha256(str(project.root).encode()).hexdigest()[:8]
    place = project_tools.CACHE / "verify" / f"{project.root.name}-{mark}"
    place.mkdir(parents=True, exist_ok=True)
    lock = (place / "lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise KitError("another verify of this project is running")
    # An old result must not outlive a run that breaks off.
    for file in [desk / RESULT, *desk.glob("*.log")]:
        file.unlink(missing_ok=True)

    covered = gate.fingerprint(gate.contents(project))
    started, began = datetime.datetime.now().astimezone(), time.monotonic()
    commits = {}
    if is_clean:
        copies = Copies(place / "copies", roots)
        commits = {root.name: copies.update(root) for root in roots}
        checked = Project(copies.of(project.root), project.kit)
        print("checking committed code: " + ", ".join(f"{name} {commit[:7]}" for name, commit in commits.items()), flush=True)
    else:
        checked = project
        reasons = [f"{name} has {len(files)} uncommitted files" for name, files in changes.items()]
        reasons += [f"{root.name} has no git" for root in without_git]
        print("checking the working folder: " + ", ".join(reasons), flush=True)
    build = place / ("build" if is_clean else "build-working")
    build.mkdir(exist_ok=True)

    steps = [Step(LINTERS), *(Step(step["name"]) for step in settings)]
    for number, step in enumerate(steps):
        log = desk / f"{number}-{re.sub(r'[^a-z0-9]+', '-', step.name.lower()).strip('-')}.log"
        step.log, since = log.relative_to(project.root).as_posix(), time.monotonic()
        if number:
            run_step(step, settings[number - 1], checked.root, build, log)
        else:
            run_linters(step, checked, log)
        step.seconds = time.monotonic() - since
        print(f"{step.status.upper()}: {step.name}, {step.seconds:.0f} s", flush=True)
        for line in step.said:
            print(f"  {line}")
        if step.status != PASSED:
            print(f"  all of it: {step.log}")
            break
    result = steps[-1].status if steps[-1].status != SKIPPED else next(s.status for s in steps if s.status in (FAILED, NOT_RUN))
    # Copies can't change under a build; the working folder can, and then the result belongs to no version of it.
    is_moved = not is_clean and gate.fingerprint(gate.contents(project)) != covered
    if is_moved:
        covered = None
        print("files changed while it ran, so this result is for no version of the code: run it again")
    skipped = [step.name for step in steps if step.status == SKIPPED]
    if skipped:
        print(f"SKIPPED: {', '.join(skipped)}")
    (desk / RESULT).write_text(json.dumps({
        "result": result, "fingerprint": covered, "clean": is_clean, "commits": commits, "uncommitted": changes,
        "started": started.isoformat(timespec="seconds"),
        "seconds": round(time.monotonic() - began, 1), "steps": [step.as_json() for step in steps],
    }, indent=2, ensure_ascii=False) + "\n")
    ending = "" if is_clean else ", with uncommitted changes" if changes else ", without git"
    print(f"RESULT: {result.upper()}{ending}")
    return EXITS[result]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--clean", action="store_true")
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path.cwd())
    options = parser.parse_args()
    try:
        return verify(Project(options.root), options.clean)
    except KitError as error:
        print(f"STOP: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
