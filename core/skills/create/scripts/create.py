"""The mechanical part of making a skill. What needs judgement is in the skill's own steps.

Usage, from the project's root:

  create.py list                      every skill of the kit, of this project and of this person
  create.py new <name> --in <place>   makes the folder and a SKILL.md to fill in; <place> is `core`, a pack or `project`
  create.py check <name>              what is still wrong with a skill of the kit or of this project

`new` writes to the kit's own folder, never to an installed copy, and never over something that exists.
Exit status: 1 when `check` found a problem, 2 when something has to be put right first.
"""
import argparse
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "scripts"))
sys.dont_write_bytecode = True

from kit import KitError, available_packs, source  # noqa: E402

PROJECT = "project"
PLUGIN = ".claude-plugin/plugin.json"
NAME = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
NAME_LENGTH = 64
# Claude Code's limit. Descriptions of all skills are in every session, so a short one is cheaper too.
DESCRIPTION_LENGTH = 1024
BODY_LINES = 150
FIELD = re.compile(r"^([a-z-]+):\s*(.*)$")
TO_FILL = re.compile(r"\{\{[^}]*\}\}")
KIT_PATH = re.compile(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]*\w)")
OWN_PATH = re.compile(r"[`(]((?:scripts|references|examples|templates)/[\w./-]*\w)")
PROJECT_PATH = re.compile(r"(?<![\w/])(\.claude/skills/[\w./-]*\w)")

SKELETON = """---
name: {name}
description: {{{{what it does, in one clause}}}}. Use when {{{{the words a person would say to ask for it}}}}.
allowed-tools: {{{{only the tools the steps use}}}}
---

{{{{One or two sentences: what is true when this skill has finished.}}}}

Not for: {{{{the nearest thing it doesn't do, and what does that instead}}}}.

## 1. Check first

{{{{What must be true before the first step. If it isn't: say what is wrong and stop.}}}}

## 2. {{{{First step}}}}

{{{{What to do, and why when that isn't obvious.}}}}

## Example

{{{{One real request, and what the result looks like.}}}}
"""


def folders(kit: pathlib.Path, root: pathlib.Path) -> "dict[str, pathlib.Path]":
    """Where skills live, by the name of the place."""
    places = {pack: kit / pack / "skills" for pack in available_packs(kit)}
    return {**places, PROJECT: root / ".claude/skills", "personal": pathlib.Path.home() / ".claude/skills"}


def skills(kit: pathlib.Path, root: pathlib.Path) -> "list[tuple[str, pathlib.Path]]":
    return [
        (place, file.parent)
        for place, folder in folders(kit, root).items()
        for file in sorted(folder.glob("*/SKILL.md"))
    ]


def read(skill: pathlib.Path) -> "tuple[dict[str, str], list[str]]":
    """The fields above a skill's text, and the lines of the text."""
    lines = (skill / "SKILL.md").read_text().splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return {}, lines
    end = lines.index("---", 1)
    matches = [FIELD.match(line) for line in lines[1:end]]
    return {match.group(1): match.group(2).strip() for match in matches if match}, lines[end + 1:]


def show(kit: pathlib.Path, root: pathlib.Path) -> int:
    for place, skill in skills(kit, root):
        print(f"{skill.name} ({place}): {read(skill)[0].get('description', 'no description')}")
    return 0


def name_problem(name: str) -> "str | None":
    if not NAME.fullmatch(name) or len(name) > NAME_LENGTH:
        return f"`{name}`: a name is lowercase words joined by dashes, at most {NAME_LENGTH} characters"
    return None


def new(kit: pathlib.Path, root: pathlib.Path, name: str, place: str) -> int:
    problem = name_problem(name)
    if problem:
        raise KitError(problem)
    places = folders(kit, root)
    del places["personal"]
    if place not in places:
        raise KitError(f"there is no place `{place}`; choose one of {', '.join(places)}")
    taken = [other for other, skill in skills(kit, root) if skill.name == name]
    if taken:
        raise KitError(f"there is already a skill `{name}` ({', '.join(taken)}): change that one, or choose another name")
    skill = places[place] / name
    if place == PROJECT and skill.exists():
        raise KitError(f"{skill} exists already; look at what it is first")
    skill.mkdir(parents=True, exist_ok=True)
    (skill / "SKILL.md").write_text(SKELETON.format(name=name))
    print(f"made {skill / 'SKILL.md'}")
    if place != PROJECT:
        register(kit, place)
    return 0


def registered(kit: pathlib.Path) -> "list[str]":
    listed = json.loads((kit / PLUGIN).read_text()).get("skills", [])
    return [path.rstrip("/") for path in ([listed] if isinstance(listed, str) else listed)]


def register(kit: pathlib.Path, place: str) -> None:
    folder = f"./{place}/skills"
    if folder in registered(kit):
        return
    text = (kit / PLUGIN).read_text()
    # Only this list changes: the rest of the file stays as the author wrote it.
    listed = ", ".join(f'"{path}"' for path in [*registered(kit), folder])
    changed, count = re.subn(r'"skills":\s*(?:\[[^\]]*\]|"[^"]*")', lambda _: f'"skills": [{listed}]', text, count=1)
    if not count:
        raise KitError(f"{PLUGIN} has no `skills` list: add {folder} to it")
    (kit / PLUGIN).write_text(changed)
    print(f"added {folder} to {PLUGIN}")


def problems(kit: pathlib.Path, root: pathlib.Path, place: str, skill: pathlib.Path) -> "list[str]":
    fields, body = read(skill)
    text = "\n".join(body)
    whole = (skill / "SKILL.md").read_text()
    found = []
    if not fields:
        return ["SKILL.md doesn't start with its fields between two `---` lines"]
    if name_problem(skill.name):
        found.append(name_problem(skill.name))
    if fields.get("name") != skill.name:
        found.append(f"`name` is `{fields.get('name', '')}`, the folder is `{skill.name}`")
    if [other.name for _, other in skills(kit, root)].count(skill.name) > 1:
        found.append(f"another skill is called `{skill.name}` too: see `list`")

    description = fields.get("description", "")
    if len(description) > DESCRIPTION_LENGTH:
        found.append(f"the description has {len(description)} characters, the limit is {DESCRIPTION_LENGTH}")
    if not re.search(r"\bUse\b", description):
        found.append("the description has no `Use when …` part: Claude won't know when to start it")
    if len(body) > BODY_LINES:
        found.append(f"{len(body)} lines, the limit is {BODY_LINES}: move details to a file that is read only when needed")
    found += [f"not filled in: {place_}" for place_ in TO_FILL.findall(whole)]

    for path in dict.fromkeys(KIT_PATH.findall(text)):
        if not (kit / path).exists():
            found.append(f"names {path}, and the kit has no such file")
        parts = pathlib.PurePosixPath(path).parts
        if len(parts) > 2 and parts[1] == "skills" and parts[2] != skill.name:
            found.append(f"reaches into another skill's folder: {path}")
        if place == PROJECT:
            found.append(f"a project's skill can't find the kit: {path}")
    for path in dict.fromkeys(OWN_PATH.findall(text)):
        if not (skill / path).exists():
            found.append(f"names {path}, and the skill has no such file")
    if place == PROJECT:
        for path in dict.fromkeys(PROJECT_PATH.findall(text)):
            if not (root / path).exists():
                found.append(f"names {path}, and the project has no such file")
    elif f"./{place}/skills" not in registered(kit):
        found.append(f"./{place}/skills isn't in {PLUGIN}: Claude won't see the skill")

    scripts = [file for file in skill.glob("scripts/*") if file.suffix in {".py", ".sh"}]
    if scripts and not any(file.name.startswith("test_") for file in scripts):
        found.append("its scripts have no test")
    return found


def check(kit: pathlib.Path, root: pathlib.Path, name: str) -> int:
    chosen = [(place, skill) for place, skill in skills(kit, root) if skill.name == name and place != "personal"]
    if not chosen:
        raise KitError(f"there is no skill `{name}` in the kit or in this project")
    found = [problem for place, skill in chosen for problem in problems(kit, root, place, skill)]
    print("\n".join(f"PROBLEM: {problem}" for problem in dict.fromkeys(found)) or f"{name}: nothing to put right")
    return 1 if found else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("list")
    making = steps.add_parser("new")
    making.add_argument("name")
    making.add_argument("--in", dest="place", required=True)
    steps.add_parser("check").add_argument("name")
    options = parser.parse_args()
    root = pathlib.Path.cwd()
    try:
        kit = source()
        if options.step == "list":
            return show(kit, root)
        if options.step == "new":
            return new(kit, root, options.name, options.place)
        return check(kit, root, options.name)
    except KitError as error:
        print(f"STOP: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
