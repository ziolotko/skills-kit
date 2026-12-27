"""Connects a project to the kit. The setup skill asks the questions; this does the rest.

Usage, from the project's root:

  setup.py look                  what the project is, which packs fit, what is there already. Changes nothing
  setup.py apply <pack>...       writes `.claude/kit.json`, links the packs' rules, says what is missing

Running it again is safe: it adds packs and links that are missing and leaves everything else as it is.

The rules are linked, not copied, as `.claude/rules/<pack>`, so Claude reads them while it writes code. A link holds
the path of the kit on this computer: other people who clone the project don't get those rules from it.
"""
import argparse
import json
import os
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "scripts"))
sys.dont_write_bytecode = True

from kit import CORE, SETTINGS, KitError, Project, available_packs, matcher, read_pack, source, with_needs  # noqa: E402

DEPTH = 4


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


def link_state(root: pathlib.Path, kit: pathlib.Path, pack: str) -> str:
    """`none` when the pack has no rules, else `linked`, `missing`, or `other` for something else in that place."""
    rules, link = kit / pack / "rules", root / ".claude/rules" / pack
    if not rules.is_dir():
        return "none"
    if link.is_symlink() and link.resolve() == rules.resolve():
        return "linked"
    return "other" if link.exists() or link.is_symlink() else "missing"


def doubles(root: pathlib.Path, kit: pathlib.Path, packs: "list[str]") -> "list[str]":
    """The project's own copies of rules a pack brings: both would be loaded, and one day they disagree."""
    names = {file.name for pack in packs for file in (kit / pack / "rules").glob("*.md")}
    folder = root / ".claude/rules"
    return sorted(
        file.relative_to(root).as_posix()
        for file in folder.rglob("*.md")
        if file.name in names and kit.resolve() not in file.resolve().parents
    )


def report(root: pathlib.Path, kit: pathlib.Path, packs: "list[str]") -> int:
    """What is still missing for a review to work."""
    count = 0
    for name, tool in Project(root).tools().items():
        program = tool["run"][0]
        if not (shutil.which(program) or (root / program).is_file()):
            count += 1
            print(f"NOT INSTALLED: {program}, for the tool {name}")
    for pack in packs:
        if link_state(root, kit, pack) == "other":
            count += 1
            print(f"IN THE WAY: .claude/rules/{pack} isn't the link to the pack's rules; it was left alone")
    for file in doubles(root, kit, packs):
        count += 1
        print(f"DOUBLE: {file} is also in a pack")
    if count == 0:
        print("nothing is missing")
    return 0


def look(root: pathlib.Path) -> int:
    near, kit = files_near(root), source()
    print(f"kit: {kit}")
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
    if chosen:
        report(root, kit, chosen)
    return 0


def apply(root: pathlib.Path, names: "list[str]") -> int:
    kit, path = source(), root / SETTINGS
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

    packs = Project(root).pack_names
    for pack in packs:
        if link_state(root, kit, pack) == "missing":
            link = root / ".claude/rules" / pack
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to((kit / pack / "rules").resolve(), target_is_directory=True)
            print(f"linked .claude/rules/{pack} → {kit / pack / 'rules'}")
    return report(root, kit, packs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["look", "apply"])
    parser.add_argument("packs", nargs="*")
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path.cwd())
    options = parser.parse_args()
    root = options.root.resolve()
    try:
        return look(root) if options.step == "look" else apply(root, options.packs)
    except KitError as error:
        print(f"STOP: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
