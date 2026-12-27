"""Does everything of a review that needs no judgement, and writes one task per reviewer.

Usage, from the project's root:

  prepare.py changes             what changed since the base branch (without git: since the last review)
  prepare.py all                 the whole project
  prepare.py paths <path>...     those files and folders
  prepare.py eval [<case>...]    the packs' eval cases instead of the project's code
  prepare.py fix [<path>...]     run the tools' fixes, on the changes or on those paths
  prepare.py mark                remember now as the last review, for a project without git

  --lens a,b      only these lenses
  --one, --team   one agent with every lens, or one per lens; without either the size decides

It writes to `.claude/review/.scope/`: `<task>.txt` for each reviewer, and what that names: its guide (principles,
lens, rules, examples), its diff and its tool output. The last lines say who reviews.

Exit status: 2 when something has to be put right first, 3 when a tool couldn't run (the tasks are written, but its
silence isn't clean code), 4 when a file has no reader.
"""
import argparse
import pathlib
import shutil
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[3] / "scripts")]
sys.dont_write_bytecode = True

import lenses as lens_files  # noqa: E402
import scope as scopes  # noqa: E402
import tools as project_tools  # noqa: E402
from kit import KitError, Project, matcher, source  # noqa: E402

# Up to here one agent reviews with every lens: the largest scope one agent was measured on (60 files, 215 KB).
ONE_AGENT_FILES = 60
ONE_AGENT_BYTES = 220_000
SHARD_FILES = 50
SHARD_BYTES = 250_000
# One `Read` returns about 25,000 tokens; a longer guide would come back cut off.
GUIDE_BYTES = 60_000
# More lines of one tool teach a reader nothing new and cost tokens; `all.tools.txt` keeps every one.
LENS_LINES = 30
WALK_LINE = 120
REPORT_LINES = 5
# Reviewers read the kit's rules; whoever writes code here reads the project's copies.
COPIES = {
    "outdated": "the kit has newer ones; a new session or the setup skill refreshes them",
    "edited": "changed in this project, and reviewers don't see the change",
    "linked": "Claude Code doesn't load them through a link; the setup skill makes copies",
}


def size_of(project: Project, files: "list[str]") -> int:
    return sum((project.root / file).stat().st_size for file in files)


def shards(project: Project, lens: lens_files.Lens, files: "list[str]") -> "list[list[str]]":
    """The files in pieces one agent can read. Sorted paths keep a package together."""
    is_small = len(files) <= SHARD_FILES and size_of(project, files) <= SHARD_BYTES
    if is_small or lens.values("shard") == ["never"]:
        return [files]
    pattern = matcher(lens.values("every-shard"))
    common = [file for file in files if pattern.match(file)]
    pieces, piece, size = [], [], 0
    for file in (file for file in files if file not in set(common)):
        bytes_ = size_of(project, [file])
        if piece and (len(piece) >= SHARD_FILES or size + bytes_ > SHARD_BYTES):
            pieces.append(piece)
            piece, size = [], 0
        piece.append(file)
        size += bytes_
    return [common + piece for piece in [*pieces, piece] if piece] or [files]


def in_parts(text: str, limit: int) -> "list[str]":
    parts, part, size = [], [], 0
    for line in text.splitlines(keepends=True):
        length = len(line.encode())
        if part and size + length > limit:
            parts.append("".join(part))
            part, size = [], 0
        part.append(line)
        size += length
    return [*parts, "".join(part)]


def quoted(lines: "list[str]", number: int) -> str:
    """The line, with the ones after it while it is too short to say what it does."""
    text = lines[number - 1].strip()
    for line in lines[number:number + 4]:
        if len(text) >= WALK_LINE // 3:
            break
        text = f"{text} {line.strip()}"
    return text[:WALK_LINE].rstrip()


def walk_list(project: Project, lens: lens_files.Lens, files: "list[str]", everything: "list[str]") -> "tuple[str, int]":
    """Every place the lens's `Walk` asks about, and how many there are. A glob looks beyond the task's files."""
    text, total = [], 0
    for name, pattern, glob, question in lens.walks():
        looked = [file for file in everything if matcher([glob]).match(file)] if glob else files
        places, count = [], 0
        for file in looked:
            content = (project.root / file).read_text(errors="replace")
            starts = [match.end() - len(match.group().lstrip()) for match in pattern.finditer(content)]
            if starts:
                lines = content.splitlines()
                numbers = [content.count("\n", 0, start) + 1 for start in starts]
                places += [file, *(f"  {number}: {quoted(lines, number)}" for number in numbers)]
                count += len(starts)
        if count:
            text += [f"## {lens.name}: {name}, {count} places", question, "", *places, ""]
            total += count
    return "\n".join(text), total


class Desk:
    """The folder with the reviewers' tasks."""

    def __init__(self, project: Project) -> None:
        self.project = project
        self.folder = project.root / scopes.WORK
        if self.folder.exists():
            shutil.rmtree(self.folder)
        self.folder.mkdir(parents=True)
        (self.folder / ".gitignore").write_text("*\n")

    def write(self, name: str, text: str) -> str:
        (self.folder / name).write_text(text)
        return f"{scopes.WORK}/{name}"

    def task(self, name: str, sections: "list[tuple[str, list[str]]]") -> None:
        text = "\n\n".join("\n".join([f"# {title}", *lines]) for title, lines in sections if lines)
        self.write(f"{name}.txt", text + "\n")


def eval_files(project: Project, chosen: "list[str]") -> "tuple[list[str], pathlib.Path]":
    """Copies the cases into the project, where reviewers may read them and see no answers."""
    folders = [folder / lens_files.IN_PACK / "evals" for folder in project.folders]
    folders = [folder for folder in folders if (folder / "cases").is_dir()]
    if len(folders) != 1:
        raise KitError(f"{len(folders)} packs of this project have eval cases; exactly one must")
    cases = {case.name: case for case in sorted((folders[0] / "cases").iterdir()) if case.is_dir()}
    unknown = sorted(set(chosen) - set(cases))
    if unknown:
        raise KitError(f"there is no eval case {', '.join(unknown)}")
    files = []
    for name in chosen or cases:
        target = project.root / scopes.WORK / "cases" / name
        shutil.copytree(cases[name], target)
        files += [file.relative_to(project.root).as_posix() for file in sorted(target.rglob("*")) if file.is_file()]
    return [file for file in files if not file.endswith(".DS_Store")], folders[0]


def fix(project: Project, paths: "list[str]") -> int:
    files = scopes.named_files(project, paths) if paths else scopes.changed_files(project)[0]
    results = project_tools.run(project, files, "fix")
    print("\n".join(result.summary for result in results) or "no tool here has a fix for these files")
    return 3 if any(result.failure or result.status for result in results) else 0


def prepare(project: Project, options: argparse.Namespace) -> int:
    root, mode = project.root, options.mode
    base, deleted, evals = None, [], None
    project.tools()
    lenses = lens_files.load(project)
    chosen = options.lens.split(",") if options.lens else list(lenses)
    unknown = sorted(set(chosen) - set(lenses))
    if unknown:
        raise KitError(f"there is no lens {', '.join(unknown)}; there are {', '.join(lenses)}")

    if mode == "changes":
        scope, deleted, base, origin = scopes.changed_files(project)
    elif mode == "all":
        scope, origin = scopes.all_files(project), "the whole project"
    elif mode == "paths":
        if not options.names:
            raise KitError("name the files or folders to review")
        scope, origin = scopes.named_files(project, options.names), "named paths"
    desk = Desk(project)
    if mode == "eval":
        scope, evals = eval_files(project, options.names)
        origin = f"eval cases of {evals.parents[2].name}"
    if not scope:
        print(f"nothing to review: {origin}")
        if deleted:
            print(f"only deleted: {', '.join(deleted)}")
        return 0

    print(f"packs: {', '.join(project.pack_names)}")
    print(f"scope: {len(scope)} files, {origin}")
    copies = project.rule_copies()
    for state, meaning in COPIES.items():
        names = [copy for copy, found in copies.items() if found == state]
        if names:
            print(f"RULES {state.upper()}: {', '.join(names)}: {meaning}")
    if deleted:
        print(f"deleted, look for what still uses them: {', '.join(deleted)}")

    unread = matcher(project.joined("unread"))
    offered = [file for file in scope if not unread.match(file)]
    readers, running = {}, []
    for lens in lenses.values():
        reads, searches = lens.reads(offered), lens.searches(offered)
        reason = lens.missing(root) or (None if reads or searches else "nothing in scope for it")
        if reason:
            print(f"{lens.name}: doesn't run, {reason}")
            continue
        readers[lens.name] = set(reads)
        if lens.name in chosen:
            running.append(lens)
    has_reader = set().union(*readers.values()) if readers else set()
    orphans = [file for file in offered if file not in has_reader]
    if orphans:
        print("\n".join(f"UNEXPECTED: nobody reads {file}" for file in orphans))
        return 4
    if len(offered) < len(scope):
        print(f"unread on purpose: {len(scope) - len(offered)} files")
    if not running:
        print("no lens to run")
        return 0

    results = [] if mode == "eval" else project_tools.run(project, scope)
    output = project_tools.Output(results, scope)
    desk.write("all.tools.txt", "\n".join(output.all or ["clean"]) + "\n")
    related = scopes.related_files(project, scope) if mode == "changes" else []

    read = [file for file in offered if any(file in readers[lens.name] for lens in running)]
    is_small = len(read) <= ONE_AGENT_FILES and size_of(project, read) <= ONE_AGENT_BYTES
    is_one = options.one or (is_small and not options.team)

    # A case must not send its reviewer into the project around it.
    everything = offered if mode == "eval" else scopes.all_files(project)

    def write_task(name: str, group: "list[lens_files.Lens]", files: "list[str]") -> None:
        guide = lens_files.guide(project, group)
        parts = [desk.write(f"{name}.guide-{number}.md", part) for number, part in enumerate(in_parts(guide, GUIDE_BYTES), 1)]
        searches = [file for lens in group for file in lens.searches(offered) if file not in files]
        globs = [glob for lens in group for glob in lens.values("searches")]
        diff = scopes.git(root, "diff", "--relative", base, "--", *files).stdout if base and files else ""
        said = project_tools.shortened(output.for_files(set(files)), LENS_LINES)
        walks = [walk_list(project, lens, [file for file in files if file in readers[lens.name]], everything) for lens in group]
        walk, places = "\n".join(text for text, _ in walks if text), sum(count for _, count in walks)
        desk.task(name, [
            ("Guide: read first, all of it", parts),
            ("Project documents: read next", [str(file) for file in lens_files.documents(project, group)]),
            ("Tool output: already reported, never repeat it", [desk.write(f"{name}.tools.txt", "\n".join(said))] if said else []),
            ("Review: read in full", files),
            ("Walk: answer its question at every place", [desk.write(f"{name}.walk.md", walk)] if walk else []),
            # The whole project is a pattern to search; a change is short enough to name.
            ("Search: open only where a search leads", list(dict.fromkeys(globs if mode == "all" else searches))),
            ("Diff: what changed in these files", [desk.write(f"{name}.diff", diff)] if diff else []),
            ("Related: they use what changed, context only", related),
        ])
        print(
            f"TASK {name}: {len(files)} files, {size_of(project, files) // 1000} KB; "
            f"guide {len(guide.encode()) // 1000} KB; {len(said)} tool lines; {places} places to walk"
        )

    if is_one:
        write_task("one-agent", running, read)
    else:
        for lens in running:
            pieces = shards(project, lens, [file for file in offered if file in readers[lens.name]])
            for number, piece in enumerate(pieces, 1):
                write_task(lens.name if len(pieces) == 1 else f"{lens.name}-{number}", [lens], piece)

    for result in results:
        print(result.summary)
    for line in project_tools.shortened(output.unread(set(read)), REPORT_LINES):
        print(f"FOR THE REPORT: {line}")
    if evals:
        print(f"EVALS: {source() / evals.relative_to(project.kit)}")
    setup = "ONE AGENT" if is_one else "TEAM"
    print(f"{setup}: lenses {', '.join(lens.name for lens in running)}")
    return 3 if any(result.failure for result in results) else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("mode", choices=["changes", "all", "paths", "eval", "fix", "mark"])
    parser.add_argument("names", nargs="*")
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path.cwd())
    parser.add_argument("--lens", default="")
    size = parser.add_mutually_exclusive_group()
    size.add_argument("--one", action="store_true")
    size.add_argument("--team", action="store_true")
    # Options may stand before the names or after them.
    options = parser.parse_intermixed_args()
    try:
        project = Project(options.root)
        if options.mode == "mark":
            scopes.mark(project.root)
            print("remembered: the next review covers what changes after this moment")
            return 0
        if options.mode == "fix":
            return fix(project, options.names)
        return prepare(project, options)
    except KitError as error:
        print(f"STOP: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
