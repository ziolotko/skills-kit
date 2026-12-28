"""Which files a review covers. Paths are relative to the project's root."""
import datetime
import os
import pathlib
import re
import subprocess

from kit import RECORD, RULES, KitError, Project

MARKER = ".claude/review/.last-review"
WORK = ".claude/review/.scope"
VERIFY = ".claude/verify"
RELATED_FILES = 30
SOURCE_BYTES = 1_000_000


def git(root: pathlib.Path, *arguments: str) -> "subprocess.CompletedProcess[str]":
    return subprocess.run(["git", "-C", str(root), *arguments], capture_output=True, text=True, errors="replace")


def filtered(project: Project, files: "list[str]") -> "list[str]":
    """The files of a type some pack reviews, outside ignored folders and prefixes. Copies are reviewed in the kit."""
    extensions = tuple(f".{extension}" for extension in project.joined("extensions"))
    folders = {name for pack in project.packs.values() for name in pack.get("ignore", [])}
    copies = {f"{RULES}/{copy}" for copy in project.rule_copies()}
    copies |= {f"{RULES}/{pack}/{RECORD}" for pack in project.pack_names}
    prefixes = [prefix.rstrip("/") for prefix in [WORK, MARKER, VERIFY, *project.settings.get("ignore", [])]]
    return sorted(
        file
        for file in set(files)
        if file.endswith(extensions)
        and file not in copies
        and not folders & set(pathlib.PurePosixPath(file).parts[:-1])
        and not any(file == prefix or file.startswith(prefix + "/") for prefix in prefixes)
    )


def walk(project: Project, start: pathlib.Path) -> "list[str]":
    skipped = {name for pack in project.packs.values() for name in pack.get("ignore", [])}
    found = []
    for folder, subfolders, names in os.walk(start):
        subfolders[:] = [name for name in subfolders if name not in skipped]
        found += [(pathlib.Path(folder) / name).relative_to(project.root).as_posix() for name in names]
    return found


def all_files(project: Project) -> "list[str]":
    return filtered(project, walk(project, project.root))


def named_files(project: Project, paths: "list[str]") -> "list[str]":
    files = []
    for path in paths:
        full = pathlib.Path(path) if pathlib.Path(path).is_absolute() else project.root / path
        full = full.resolve()
        if not full.exists():
            raise KitError(f"there is no {path}")
        if full != project.root and project.root not in full.parents:
            raise KitError(f"{path} is outside the project")
        files += walk(project, full) if full.is_dir() else [full.relative_to(project.root).as_posix()]
    return filtered(project, files)


def base_of(root: pathlib.Path) -> "str | None":
    """The commit a change is compared with; nothing without git or without a first commit."""
    if git(root, "rev-parse", "--verify", "--quiet", "HEAD").returncode:
        return None
    for candidate in ("origin/main", "origin/master", "main", "master"):
        if git(root, "rev-parse", "--verify", "--quiet", candidate).returncode == 0:
            merge_base = git(root, "merge-base", "HEAD", candidate)
            if merge_base.returncode == 0:
                return merge_base.stdout.strip()
    return "HEAD"


def changed_files(project: Project) -> "tuple[list[str], list[str], str | None, str]":
    """The changed files, the deleted ones, the base for a diff, and where the list came from."""
    root = project.root
    base = base_of(root)
    if base:
        # `-z`: names come as they are, not quoted.
        changed = git(root, "diff", "-z", "--name-only", "--relative", base).stdout.split("\0")
        new = git(root, "ls-files", "-z", "--others", "--exclude-standard").stdout.split("\0")
        files = filtered(project, [file for file in changed + new if file])
        there = [file for file in files if (root / file).is_file()]
        return there, sorted(set(files) - set(there)), base, f"git: committed, staged and new changes since {base[:9]}"
    marker = root / MARKER
    if not marker.exists():
        raise KitError("nothing to compare with: no git history and no earlier review. Review `all`, or name paths")
    since = marker.stat().st_mtime
    files = [file for file in all_files(project) if (root / file).stat().st_mtime > since]
    return files, [], None, f"no git: files modified since {datetime.datetime.fromtimestamp(since):%Y-%m-%d %H:%M}"


def mark(root: pathlib.Path) -> None:
    (root / MARKER).parent.mkdir(parents=True, exist_ok=True)
    (root / MARKER).touch()


def related_files(project: Project, scope: "list[str]") -> "list[str]":
    """Files outside the scope that use a type declared in it, those with the most uses first."""
    patterns = [re.compile(pack["declares"]) for pack in project.packs.values() if pack.get("declares")]
    texts = {}
    for file in all_files(project):
        path = project.root / file
        if path.stat().st_size <= SOURCE_BYTES:
            texts[file] = path.read_text(errors="replace")
    in_scope = set(scope)
    names = {name for file in scope for pattern in patterns for name in pattern.findall(texts.get(file, ""))}
    if not names:
        return []
    uses = re.compile(r"\b(?:" + "|".join(map(re.escape, sorted(names))) + r")\b")
    # Only code files: a document that names a type isn't broken by a change to it.
    kinds = {pathlib.PurePosixPath(file).suffix for file in scope if any(p.search(texts.get(file, "")) for p in patterns)}
    counts = {
        file: len(set(uses.findall(text)))
        for file, text in texts.items()
        if file not in in_scope and pathlib.PurePosixPath(file).suffix in kinds
    }
    ranked = sorted((file for file, count in counts.items() if count), key=lambda file: (-counts[file], file))
    return ranked[:RELATED_FILES]
