"""Leaked keys and passwords, in the history of every repository and in what isn't committed yet."""
import json
import pathlib
import shutil
import subprocess
import tempfile

import gate
from kit import Project
from repositories import is_repository, uncommitted
from steps import FAILED, NOT_RUN, PASSED, SECONDS, SHOWN_LINES, Step

GITLEAKS = "gitleaks"
# Its own exit status for an error is 1, the same as for a leak.
LEAKED = 10


def leaks(root: pathlib.Path, kind: str, target: pathlib.Path, folder: pathlib.Path) -> "list[str]":
    """What gitleaks finds, one line each, without the secret. `root` holds the author's exceptions."""
    report = folder / "report.json"
    report.unlink(missing_ok=True)
    command = [
        GITLEAKS, kind, "--no-banner", "--no-color", "--redact", "--ignore-gitleaks-allow", "--exit-code", str(LEAKED),
        "--report-format", "json", "--report-path", str(report), "--gitleaks-ignore-path", str(root),
    ]
    if (root / ".gitleaks.toml").is_file():
        command += ["--config", str(root / ".gitleaks.toml")]
    done = subprocess.run(
        [*command, "."], cwd=target, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace",
        env=gate.git_environment(), timeout=SECONDS,
    )
    if done.returncode not in (0, LEAKED) or not report.is_file():
        raise OSError(f"{GITLEAKS} ended with {done.returncode}: {done.stderr.strip()[-300:]}")
    found = json.loads(report.read_text())
    return [
        f"{root.name}/{leak['File']}:{leak['StartLine']}: {leak['RuleID']}"
        + (f", in commit {leak['Commit'][:7]}" if leak.get("Commit") else ", not committed yet")
        for leak in found
    ]


def run(step: Step, project: Project, roots: "list[pathlib.Path]", log: pathlib.Path) -> None:
    if not shutil.which(GITLEAKS):
        step.status = NOT_RUN
        step.said = [f"{GITLEAKS} isn't installed (`brew install {GITLEAKS}`); `\"secrets\": false` leaves this step out"]
        return
    found = []
    try:
        for root in roots:
            has_history = is_repository(root)
            with tempfile.TemporaryDirectory() as name:
                folder, copies = pathlib.Path(name), pathlib.Path(name) / "files"
                copies.mkdir()
                if has_history:
                    found += leaks(root, "git", root, folder)
                # Only what git would take: ignored files, such as a local `.env`, are allowed to hold keys.
                for file in uncommitted(root) if has_history else gate.files_of(project, root):
                    if (root / file).is_file() and not (root / file).is_symlink():
                        (copies / file).parent.mkdir(parents=True, exist_ok=True)
                        shutil.copyfile(root / file, copies / file)
                found += leaks(root, "dir", copies, folder)
    except (OSError, subprocess.TimeoutExpired) as error:
        step.status, step.said = NOT_RUN, [str(error)]
        return
    log.write_text("\n".join(found or ["nothing found"]) + "\n")
    step.status = FAILED if found else PASSED
    step.said = found[:SHOWN_LINES]
