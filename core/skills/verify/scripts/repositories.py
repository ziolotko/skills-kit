"""What verify asks of git, and its fresh copies of committed code."""
import os
import pathlib
import subprocess

import gate
from kit import KitError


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
