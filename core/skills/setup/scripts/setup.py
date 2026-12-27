"""Connects a project to the kit. The setup skill asks the questions; this does the rest.

Usage, from the project's root:

  setup.py look                  what the project is, which packs fit, what is there already. Changes nothing
  setup.py apply [<pack>...]     writes `.claude/kit.json`, copies the packs' rules, says what is missing
  setup.py refresh               only brings the copies up to the kit. The plugin's hook runs it when a session starts,
                                 so it is silent unless a copy was edited, and does nothing where the kit isn't set up

Running it again is safe: it adds missing packs, refreshes the copies nobody edited here, and leaves everything else.

The rules are copied to `.claude/rules/<pack>/`, not linked: Claude Code doesn't load a rule with `paths` through a
link that leads out of the project. Git doesn't see the copies; each has its source in the kit.
"""
import argparse
import json
import os
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "scripts"))
sys.dont_write_bytecode = True

from kit import (  # noqa: E402
    CORE, KIT, RECORD, RULES, SETTINGS, KitError, Project, available_packs, fingerprint, matcher, read_pack, read_record,
    with_needs,
)

DEPTH = 4
IGNORE_TITLE = "# Written by Skills Kit: copies of its rules. Change them in the kit.\n"


def files_near(root: pathlib.Path) -> "list[str]":
    """Files and folders near the top: enough to see what a project is written in."""
    skipped = {name for pack in available_packs() for name in read_pack(pack).get("ignore", [])}
    found = []
    for folder, subfolders, names in os.walk(root):
        place = pathlib.Path(folder).relative_to(root)
        subfolders[:] = [name for name in subfolders if name not in skipped and not name.startswith(".")]
        found += [(place / name).as_posix() for name in [*names, *subfolders]]
        if len(place.parts) >= DEPTH:
            subfolders[:] = []
    return found


def is_kits_link(folder: pathlib.Path) -> bool:
    """A link to a pack's rules, which setup used to make."""
    target = folder.resolve()
    return folder.is_symlink() and target.name == "rules" and (target.parent / "pack.json").is_file()


def write(file: pathlib.Path, text: str) -> None:
    if file.is_symlink():
        raise KitError(f"{file} is a link; setup writes only inside the project")
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text)


def hide_from_git(folder: pathlib.Path, names: "list[str]") -> None:
    """Names every copy instead of `*`, so a rule the author adds beside them still gets into git."""
    file, text = folder / ".gitignore", IGNORE_TITLE + "".join(f"/{name}\n" for name in [".gitignore", RECORD, *names])
    before = file.read_text() if file.is_file() else ""
    if before != text and (not before or before.startswith(IGNORE_TITLE)):
        write(file, text)


def refresh(project: Project) -> "list[str]":
    """Brings the copies up to the kit and says what it did. An edited file stays, and so does what setup didn't write."""
    rules, said = project.root / RULES, []
    if project.root not in rules.resolve().parents:
        raise KitError(f"{RULES} leads out of the project; setup writes only inside it")
    for pack in project.pack_names:
        ours, theirs = project.kit / pack / "rules", project.root / RULES / pack
        if is_kits_link(theirs):
            theirs.unlink()
            said.append(f"{RULES}/{pack}: the link is gone, copies take its place")
        if theirs.is_symlink() or (theirs.exists() and not theirs.is_dir()):
            continue
        record = read_record(theirs)
        now, changed = {}, []
        for copy, state in project.rule_copies().items():
            if not copy.startswith(f"{pack}/"):
                continue
            name = copy.partition("/")[2]
            if state == "edited":
                if name in record:
                    now[name] = record[name]
                continue
            if (ours / name).is_file():
                now[name] = fingerprint(ours / name)
            if state == "outdated":
                changed.append(name)
                if name in now:
                    theirs.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(ours / name, theirs / name)
                else:
                    (theirs / name).unlink()
        if now != record:
            write(theirs / RECORD, json.dumps(now, indent=2, sort_keys=True) + "\n")
        if now:
            hide_from_git(theirs, sorted(now))
        if changed:
            said.append(f"{RULES}/{pack}: brought up to the kit: {', '.join(changed)}")
    return said


def doubles(project: Project) -> "list[str]":
    """The project's own copies of rules a pack brings: both would be loaded, and one day they disagree."""
    copies = project.rule_copies()
    names = {copy.partition("/")[2] for copy in copies}
    folder = project.root / RULES
    files = (file.relative_to(folder).as_posix() for file in folder.rglob("*.md") if file.name in names)
    return sorted(f"{RULES}/{file}" for file in files if file not in copies)


def report(project: Project) -> int:
    """What is still missing for a review to work."""
    lines = []
    for name, tool in project.tools().items():
        program = tool["run"][0]
        if not (shutil.which(program) or (project.root / program).is_file()):
            lines.append(f"NOT INSTALLED: {program}, for the tool {name}")
    for pack in project.pack_names:
        folder = project.root / RULES / pack
        if (folder.is_symlink() and not is_kits_link(folder)) or (folder.exists() and not folder.is_dir()):
            lines.append(f"IN THE WAY: {RULES}/{pack} isn't a folder setup can fill; it was left alone")
    for copy, state in project.rule_copies().items():
        if state == "outdated" or (state == "linked" and is_kits_link(project.root / RULES / copy.partition("/")[0])):
            lines.append(f"OUTDATED: {RULES}/{copy}: `apply` brings it up to the kit")
        elif state == "edited":
            lines.append(f"EDITED: {RULES}/{copy} differs from the kit; it was left alone")
    lines += [f"DOUBLE: {file} is also in a pack" for file in doubles(project)]
    print("\n".join(lines) or "nothing is missing")
    return 0


def look(root: pathlib.Path) -> int:
    near, project = files_near(root), None
    print(f"kit: {KIT}")
    chosen = []
    if (root / SETTINGS).is_file():
        project = Project(root)
        chosen = project.pack_names
        print(f"already set up with: {', '.join(project.settings['packs']) or 'core only'}")
    for name in available_packs():
        pack = read_pack(name)
        if name == CORE or name in chosen:
            continue
        pattern = matcher([glob for marker in pack.get("detect", []) for glob in (marker, f"**/{marker}")])
        signs = [file for file in near if pattern.match(file)]
        needs = f" (needs {', '.join(pack['needs'])})" if pack.get("needs") else ""
        if signs:
            print(f"FITS: {name}: {pack['description']}; found {signs[0]}")
        elif pack.get("ask"):
            print(f"ASK: {name}{needs}: {pack['ask']}")
        else:
            print(f"doesn't fit: {name}: no {' or '.join(pack.get('detect', []))}")
    return report(project) if project else 0


def apply(root: pathlib.Path, names: "list[str]") -> int:
    path = root / SETTINGS
    names = [name for name in names if name != CORE]
    with_needs(names)
    if path.is_file():
        settings = Project(root).settings
        added = [name for name in names if name not in settings["packs"]]
        if added:
            settings["packs"] = [*settings["packs"], *added]
            path.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
        print(f"{SETTINGS}: " + (f"added {', '.join(added)}" if added else "left as it is"))
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"packs": names}, indent=2) + "\n")
        print(f"{SETTINGS}: written, packs {', '.join(names) or 'core only'}")

    project = Project(root)
    print("\n".join(refresh(project)) or "rules: up to date")
    return report(project)


def refresh_quietly(root: pathlib.Path) -> int:
    """What it prints lands in the context of every session, so it speaks only when somebody has to act."""
    if not (root / SETTINGS).is_file():
        return 0
    try:
        project = Project(root)
        refresh(project)
        edited = [f"{RULES}/{copy}" for copy, state in project.rule_copies().items() if state == "edited"]
        if edited:
            print(
                f"Skills Kit: {', '.join(edited)} was edited in this project. It is a copy outside git, and the kit's "
                f"version no longer reaches it. Tell the author; the change belongs in {KIT}."
            )
    except (KitError, OSError) as error:
        print(f"Skills Kit couldn't refresh this project's rules: {error}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["look", "apply", "refresh"])
    parser.add_argument("packs", nargs="*")
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path.cwd())
    options = parser.parse_args()
    root = options.root.resolve()
    if options.step == "refresh":
        return refresh_quietly(root)
    try:
        return look(root) if options.step == "look" else apply(root, options.packs)
    except KitError as error:
        print(f"STOP: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
