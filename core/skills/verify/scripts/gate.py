"""Keeps an agent from calling work done before the project's verify has passed. Claude Code runs it as a hook.

Usage: gate.py prompt | edit | stop, with the hook's JSON on the standard input.

It is on in a project whose `.claude/kit.json` says which files matter:

  "verify": { "gate": ["**/*.swift"], ... }

  prompt  a turn begins: remembers what these files look like, here and in the repositories `beside`
  edit    an agent wrote a file: remembers it, so that a session started in another folder is covered too
  stop    the turn wants to end. When such files changed and the last verify didn't pass on exactly this content, the
          agent is sent back once to run it. An agent that still stops is let go, and the author is told: work may stop
          half-way for a question, but not silently

Not covered: files changed only by shell commands in a session started outside the project.

It never breaks a session: when it can't work, it says so to the author and lets the turn end.
"""
import contextlib
import fcntl
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "scripts"))
sys.dont_write_bytecode = True

import scope as scopes  # noqa: E402
from kit import SETTINGS, Project, matcher  # noqa: E402

# What verify runs and what it forgives is covered in every project: a weaker check isn't a pass.
CHECKS = {SETTINGS, ".gitleaks.toml", ".gitleaksignore"}
RESULT = f"{scopes.VERIFY}/result.json"
STATES = pathlib.Path.home() / ".cache/skills-kit/gate"
KEPT_SECONDS = 14 * 24 * 3600
# A turn that edits after every verify isn't sent back forever.
MOST_BLOCKS = 4
NAMED_FILES = 5
VERIFY = pathlib.Path(__file__).resolve().with_name("verify.py")


def git_environment() -> "dict[str, str]":
    """Started by a git hook, git would follow these to the hook's repository."""
    return {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}


def files_of(project: Project, root: pathlib.Path) -> "list[str]":
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        capture_output=True, text=True, errors="replace", env=git_environment(),
    )
    if listed.returncode == 0:
        return sorted({name for name in listed.stdout.split("\0") if name})
    skipped = {name for pack in project.packs.values() for name in pack.get("ignore", [])}
    found = []
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = [name for name in subfolders if name not in skipped]
        found += [(pathlib.Path(folder) / name).relative_to(root).as_posix() for name in names]
    return sorted(found)


def contents(project: Project) -> "dict[str, str]":
    """Every file the gate covers, with a hash of what is in it. A commit changes nothing here."""
    settings = project.settings.get("verify") or {}
    covers = matcher(settings.get("gate", []))
    found = {}
    for place in [".", *settings.get("beside", [])]:
        root = (project.root / place).resolve()
        for name in files_of(project, root):
            if (covers.match(name) or name in CHECKS) and (root / name).is_file():
                shown = name if place == "." else f"{place}/{name}"
                found[shown] = hashlib.sha256((root / name).read_bytes()).hexdigest()
    return found


def fingerprint(found: "dict[str, str]") -> str:
    return hashlib.sha256(json.dumps(found, sort_keys=True).encode()).hexdigest()


def gated(start: "str | None") -> "Project | None":
    """The nearest project around this path, when its gate is on."""
    if not start:
        return None
    path = pathlib.Path(start).resolve()
    for folder in [path, *path.parents]:
        if (folder / SETTINGS).is_file():
            # Read by hand first: most projects have no gate, and this runs after every edit.
            verify = json.loads((folder / SETTINGS).read_text()).get("verify")
            return Project(folder) if isinstance(verify, dict) and verify.get("gate") else None
    return None


@contextlib.contextmanager
def session_state(session: str):
    """What is remembered about a session, by project. Agents of one session edit at the same time, so it is locked."""
    STATES.mkdir(parents=True, exist_ok=True)
    file = STATES / f"{hashlib.sha256(session.encode()).hexdigest()[:16]}.json"
    with file.open("a+") as opened:
        fcntl.flock(opened, fcntl.LOCK_EX)
        opened.seek(0)
        text = opened.read()
        state = json.loads(text) if text else {}
        yield state
        opened.seek(0)
        opened.truncate()
        opened.write(json.dumps(state))


def on_prompt(event: dict) -> None:
    for old in STATES.glob("*.json"):
        if time.time() - old.stat().st_mtime > KEPT_SECONDS:
            old.unlink(missing_ok=True)
    around = map(gated, [event.get("cwd"), os.environ.get("CLAUDE_PROJECT_DIR")])
    here = {project.root: project for project in around if project}
    with session_state(event["session_id"]) as state:
        for entry in state.values():
            entry["blocks"] = 0
        for root, project in here.items():
            entry = state.setdefault(str(root), {})
            # Still open after an interrupted turn, or while a verify runs: what changed then still counts.
            if not entry.get("open"):
                entry.update(open=True, base=contents(project))


def on_edit(event: dict) -> None:
    given = event.get("tool_input", {})
    path = given.get("file_path") or given.get("notebook_path")
    project = gated(path)
    if not project:
        return
    name = pathlib.Path(path).resolve().relative_to(project.root).as_posix()
    if name in CHECKS or matcher(project.settings["verify"]["gate"]).match(name):
        with session_state(event["session_id"]) as state:
            edited = state.setdefault(str(project.root), {}).setdefault("edited", [])
            if name not in edited:
                edited.append(name)


def last_result(root: pathlib.Path, now: str) -> "str | None":
    """What the last verify said, when it looked at exactly this content."""
    try:
        result = json.loads((root / RESULT).read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return result.get("result") if result.get("fingerprint") == now else None


def is_verifying(event: dict) -> bool:
    return any(VERIFY.name in str(task.get("command", "")) for task in event.get("background_tasks") or [])


def on_stop(event: dict) -> "dict | None":
    reasons, warnings = [], []
    with session_state(event["session_id"]) as state:
        for place, entry in list(state.items()):
            project = gated(place)
            if not project or str(project.root) != place:
                del state[place]
                continue
            found = contents(project)
            now, base = fingerprint(found), entry.get("base")
            changed = set(entry.get("edited", []))
            if base is not None:
                changed |= {name for name in {*base, *found} if base.get(name) != found.get(name)}
                changed = {name for name in changed if base.get(name) != found.get(name)}
            result = last_result(project.root, now)
            if not changed or result == "passed":
                state[place] = {}
                continue
            if is_verifying(event):
                continue
            told = [now, result]
            names, more = sorted(changed), len(changed) - NAMED_FILES
            what = ", ".join(names[:NAMED_FILES]) + (f" and {more} more" if more > 0 else "")
            if entry.get("told") != told and entry.get("blocks", 0) < MOST_BLOCKS:
                entry.update(told=told, blocks=entry.get("blocks", 0) + 1)
                reasons.append(reason(project.root, result, what))
                continue
            if entry.get("warned") != told:
                warnings.append(f"Not verified: {project.root.name} ({what}). Last verify on this code: {result or 'none'}.")
            entry.update(open=False, edited=[], warned=told)
    if reasons:
        return {"decision": "block", "reason": "\n\n".join(reasons)}
    return {"systemMessage": "\n".join(warnings)} if warnings else None


def reason(root: pathlib.Path, result: "str | None", what: str) -> str:
    if result:
        return (
            f"Verify of {root.name} on the present code: {result}. The work isn't done, so don't call it done. "
            f"If the cause is in what you changed, fix it and verify again. Otherwise tell the author plainly that it "
            f"isn't verified, and why; don't change what they didn't ask for, and never the checks themselves."
        )
    return (
        f"{root.name} changed and hasn't passed verify since: {what}. Before you call the work done, run the verify skill, "
        f'in the background: python3 -I "{VERIFY}" --root "{root}". '
        f"If you stop half-way to ask something, or these changes aren't from this session, don't run it: say in one line "
        f"that the code isn't verified, and stop."
    )


def main() -> int:
    try:
        event = json.load(sys.stdin)
        answer = {"prompt": on_prompt, "edit": on_edit, "stop": on_stop}[sys.argv[1]](event)
    except Exception as error:  # noqa: BLE001 - whatever is wrong here must not stop the session
        answer = {"systemMessage": f"Skills Kit: the verify gate couldn't work, so nothing was checked: {error!r}"}
    if answer:
        print(json.dumps(answer, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
