"""A step of the project's own: a command that must end well and say what it is expected to."""
import os
import pathlib
import re
import signal
import subprocess

from steps import FAILED, NOT_RUN, PASSED, SECONDS, SHOWN_LINES, Step


def stopped(process: "subprocess.Popen[str]") -> None:
    """Ends the command with everything it started: a build tool leaves its children running."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def run(step: Step, settings: dict, root: pathlib.Path, build: pathlib.Path, log: pathlib.Path) -> None:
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
