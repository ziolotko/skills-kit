"""Proves that a project builds and passes its tests: a search for leaked keys and the linters first, then the
project's own steps, one after another.

Usage, from the project's root:

  verify.py            fresh copies of the committed code when everything is committed, else the working folder
  verify.py --clean    only committed code: stops when something isn't committed

What to run is in `.claude/kit.json`:

  "verify": {
    "beside": ["../lib"],
    "steps": [
      { "name": "Tests", "kind": "tests", "run": ["make", "test", "OUT={build}"], "expects": "[1-9]\\\\d* passed" }
    ]
  }

  gate     optional: globs of the files whose change makes this required before an agent may finish (see `gate.py`)
  secrets  optional: false to leave out the search for leaked keys and passwords
  beside   optional: other repositories the project reads by a relative path. They are copied to the same place
  name     what the report calls the step
  kind     optional: the guide in `checks/` for when it doesn't pass, such as `build` or `tests`
  run      the command as a list, started from the project's root without a shell. `{build}` becomes a folder for
           build output that stays between runs
  expects  optional: a regular expression the output must match. A test command that found no tests ends well too
  shows    optional: a regular expression for the lines worth showing when the step fails (default: the last lines)

A step passes only when its command ended with 0 and said what it `expects`. After the first step that doesn't pass
the rest is skipped.

Two steps are always there. `Secrets` runs gitleaks on the whole history of every repository and on what isn't
committed yet; it names the file and the line, never the key. What isn't a secret goes into `.gitleaksignore`, where
the author sees it: a `gitleaks:allow` in the code counts for nothing. `Linters` are the ones of the project's packs.
A new kind of check is a `check_<kind>.py` here when it needs a script of its own, and a guide in `checks/`.

`.claude/verify/result.json` holds the result for other programs, beside the full output of every step.

Exit status: 0 passed, 1 failed, 2 something has to be put right first, 3 a step couldn't run, so nothing is proven.
"""
import argparse
import datetime
import fcntl
import hashlib
import json
import pathlib
import re
import sys
import time

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[3] / "scripts")]
sys.dont_write_bytecode = True

import check_command  # noqa: E402
import check_linters  # noqa: E402
import check_secrets  # noqa: E402
import gate  # noqa: E402
import scope as scopes  # noqa: E402
import tools as project_tools  # noqa: E402
from kit import SETTINGS, KitError, Project  # noqa: E402
from repositories import Copies, is_repository, uncommitted  # noqa: E402
from steps import FAILED, NOT_RUN, PASSED, SKIPPED, Step  # noqa: E402

RESULT = "result.json"
SECRETS, LINTERS = "Secrets", "Linters"
GUIDES = pathlib.Path(__file__).resolve().parents[1] / "checks"
EXITS = {PASSED: 0, FAILED: 1, NOT_RUN: 3}
STEP_FIELDS = {"name", "kind", "run", "expects", "shows"}


def settings_of(project: Project) -> "tuple[list[pathlib.Path], list[dict]]":
    """The repositories beside the project, and its steps."""
    where = f"{SETTINGS}: `verify`"
    content = project.settings.get("verify")
    if content is None:
        raise KitError(f"{where} is missing: it says how this project is built and tested")
    if not isinstance(content, dict) or set(content) - {"gate", "secrets", "beside", "steps"}:
        raise KitError(f"{where} must be an object with `steps`, and when they are needed `beside`, `gate` and `secrets`")
    if not isinstance(content.get("secrets", True), bool):
        raise KitError(f"{where}: `secrets` must be true or false")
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
        kinds = sorted(guide.stem for guide in GUIDES.glob("*.md"))
        if step.get("kind", kinds[0]) not in kinds:
            raise KitError(f"{where}: `kind` of `{step['name']}` must be one of {', '.join(kinds)}")
        for field in ("expects", "shows"):
            try:
                re.compile(step.get(field, ""))
            except (re.error, TypeError) as error:
                raise KitError(f"{where}: `{field}` of `{step['name']}` isn't a regular expression: {error}")
    names = [step["name"] for step in steps]
    if len({*names, SECRETS, LINTERS}) != len(names) + 2:
        raise KitError(f"{where}: every step needs a name of its own, other than `{SECRETS}` and `{LINTERS}`")
    folders = [(project.root / path).resolve() for path in beside]
    for folder in folders:
        if not folder.is_dir():
            raise KitError(f"{where}: there is no {folder}")
    return folders, steps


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

    built_in = [Step(SECRETS, "secrets")] if project.settings["verify"].get("secrets", True) else []
    built_in.append(Step(LINTERS, "linters"))
    steps = [*built_in, *(Step(step["name"], step.get("kind")) for step in settings)]
    for number, step in enumerate(steps):
        log = desk / f"{number}-{re.sub(r'[^a-z0-9]+', '-', step.name.lower()).strip('-')}.log"
        step.log, since = log.relative_to(project.root).as_posix(), time.monotonic()
        if step.name == SECRETS:
            # The repositories themselves, not the copies: those know only the history of one branch.
            check_secrets.run(step, project, roots, log)
        elif step.name == LINTERS:
            check_linters.run(step, checked, log)
        else:
            check_command.run(step, settings[number - len(built_in)], checked.root, build, log)
        step.seconds = time.monotonic() - since
        print(f"{step.status.upper()}: {step.name}, {step.seconds:.0f} s", flush=True)
        for line in step.said:
            print(f"  {line}")
        if step.status != PASSED:
            if log.is_file():
                print(f"  all of it: {step.log}")
            if step.kind:
                print(f"  what to do: {GUIDES / step.kind}.md")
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
