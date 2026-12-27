"""What every script of the kit needs: where the packs are, what a project chose, and how globs match.

A pack is a folder of the kit with a `pack.json`; `core` is one too, and every project has it. What a pack adds is
always in the same place: `rules/`, and `skills/<skill>/` for what it gives to one skill, such as
`skills/review/lenses/`. Fields of `pack.json`:

  description  one line, what the pack is for
  detect       file names or globs that mean a project needs it (`Package.swift`)
  ask          instead: the question to ask, when files can't tell
  needs        packs that come with it
  extensions   the file types a review covers
  ignore       folder names nobody looks into (build output)
  unread       globs of files no reviewer reads on purpose
  declares     a regular expression whose first group is the name of a declared type
  tools        its linters and checks, by name (see `tools.py`)

A project chooses in `.claude/kit.json`:

  packs   the packs it uses, besides `core`
  tools   changes to the packs' tools by name: other fields, a new tool, or `false` to switch one off
  ignore  path prefixes a review skips
  unread  more globs of files no reviewer reads
  docs    folders where the documents a lens names may be (default: the root and `docs`)
"""
import json
import pathlib
import re

KIT = pathlib.Path(__file__).resolve().parents[2]
SETTINGS = ".claude/kit.json"
CORE = "core"
PACK_FIELDS = {"description", "detect", "ask", "needs", "extensions", "ignore", "unread", "declares", "tools"}
SETTINGS_FIELDS = {"packs", "tools", "ignore", "unread", "docs"}
TOOL_FIELDS = {"files", "skips", "run", "fix"}

GLOB_PART = re.compile(r"\*\*/|\*\*|\*|[^*]+")
GLOB_REGEX = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}


class KitError(Exception):
    """Something the author has to put right; the message says what."""


def matcher(globs: "list[str]") -> "re.Pattern[str]":
    """One pattern for all the globs; it matches nothing when there are none."""
    patterns = ["".join(GLOB_REGEX.get(part, re.escape(part)) for part in GLOB_PART.findall(glob)) for glob in globs]
    return re.compile("(?:" + "|".join(patterns) + r")\Z" if patterns else r"(?!)")


def read_json(path: pathlib.Path, fields: "set[str]") -> dict:
    try:
        content = json.loads(path.read_text())
    except json.JSONDecodeError as error:
        raise KitError(f"{path} isn't valid JSON: {error}")
    if not isinstance(content, dict):
        raise KitError(f"{path} must hold an object")
    unknown = sorted(set(content) - fields)
    if unknown:
        raise KitError(f"{path}: unknown field {', '.join(unknown)}; it knows {', '.join(sorted(fields))}")
    for field in fields - {"tools", "description", "ask", "declares"}:
        value = content.get(field, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            raise KitError(f"{path}: `{field}` must be a list of strings")
    if not isinstance(content.get("tools", {}), dict):
        raise KitError(f"{path}: `tools` must be an object, one entry per tool")
    return content


def available_packs(kit: pathlib.Path = KIT) -> "list[str]":
    return sorted(file.parent.name for file in kit.glob("*/pack.json"))


def read_pack(name: str, kit: pathlib.Path = KIT) -> dict:
    path = kit / name / "pack.json"
    if not path.is_file():
        known = ", ".join(pack for pack in available_packs(kit) if pack != CORE)
        raise KitError(f"there is no pack `{name}`; the kit has {known or 'none'}")
    return read_json(path, PACK_FIELDS)


def read_settings(root: pathlib.Path) -> dict:
    path = root / SETTINGS
    if not path.is_file():
        raise KitError(f"{path} is missing: run the kit's setup skill in this project first")
    content = read_json(path, SETTINGS_FIELDS)
    if "packs" not in content:
        raise KitError(f"{path}: `packs` is missing; write an empty list for a project that needs only core")
    return content


def with_needs(names: "list[str]", kit: pathlib.Path = KIT) -> "list[str]":
    """The packs in the order they build on each other: `core`, then what a pack needs, then the pack."""
    ordered = []

    def add(name: str, waiting: "tuple[str, ...]") -> None:
        if name in waiting:
            raise KitError(f"packs need each other in a circle: {' → '.join([*waiting, name])}")
        if name not in ordered:
            for needed in read_pack(name, kit).get("needs", []):
                add(needed, (*waiting, name))
            ordered.append(name)

    for name in [CORE, *names]:
        add(name, ())
    return ordered


def source() -> pathlib.Path:
    """The kit's own folder. An installed plugin is a copy that moves with every version: no place to link to."""
    if "cache" not in KIT.parts:
        return KIT
    cache = pathlib.Path(*KIT.parts[:KIT.parts.index("cache", KIT.parts.index("plugins")) + 1])
    known = cache.parent / "known_marketplaces.json"
    name = KIT.relative_to(cache).parts[0]
    try:
        folder = pathlib.Path(json.loads(known.read_text())[name]["installLocation"])
    except (OSError, KeyError, json.JSONDecodeError):
        raise KitError(f"can't find where the kit was installed from: {known} doesn't say")
    if not (folder / CORE / "pack.json").is_file():
        raise KitError(f"the kit isn't in {folder} any more")
    return folder


class Project:
    """A project's settings joined with what its packs bring."""

    def __init__(self, root: pathlib.Path, kit: pathlib.Path = KIT) -> None:
        self.root = root.resolve()
        self.kit = kit
        self.settings = read_settings(self.root)
        self.pack_names = with_needs(self.settings["packs"], kit)
        self.packs = {name: read_pack(name, kit) for name in self.pack_names}
        self.folders = [kit / name for name in self.pack_names]

    def joined(self, field: str) -> "list[str]":
        """A list field of every pack, then of the project."""
        values = [value for pack in self.packs.values() for value in pack.get(field, [])]
        return values + (self.settings.get(field, []) if field in SETTINGS_FIELDS else [])

    def tools(self) -> "dict[str, dict]":
        """Every tool that is on. A later pack, and then the project, changes only the fields it names."""
        tools: "dict[str, dict]" = {}
        layers = [(f"pack {name}", pack.get("tools", {})) for name, pack in self.packs.items()]
        for source, layer in [*layers, (SETTINGS, self.settings.get("tools", {}))]:
            for name, change in layer.items():
                if change is False:
                    if name not in tools:
                        raise KitError(f"{source}: there is no tool `{name}` to switch off")
                    del tools[name]
                elif isinstance(change, dict):
                    tools[name] = {**tools.get(name, {}), **change}
                else:
                    raise KitError(f"{source}: `{name}` must be an object, or false to switch it off")
        for name, tool in tools.items():
            unknown = sorted(set(tool) - TOOL_FIELDS)
            if unknown:
                raise KitError(f"tool `{name}`: unknown field {', '.join(unknown)}")
            for field in TOOL_FIELDS:
                value = tool.get(field)
                if value is None and field in ("skips", "fix"):
                    continue
                if not isinstance(value, list) or not value or not all(isinstance(item, str) for item in value):
                    raise KitError(f"tool `{name}`: `{field}` must be a list of strings")
        return tools
