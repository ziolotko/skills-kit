"""The lenses of a project, and what each one's reviewer has to read.

A lens is a Markdown file in `skills/review/lenses/` of a pack, or in the project's `.claude/review/lenses/`. Lenses with
the same name are one lens: a later pack adds to an earlier one, so MVVM adds its part to Swift's `structure` and no
agent more is started. With `replaces: [true]` it takes the place of the earlier ones. Front matter:

  applies-to   globs of the files the lens reads in full
  skips        globs taken out of this file's `applies-to`
  searches     globs of files opened only when a search leads there; they never count as read
  needs        paths the project must have (one is enough), otherwise the lens doesn't run
  rules        rule files, by name: in the packs' `rules/`, then in the project's `.claude/rules/`
  app-rules    globs of rule files that only the project has; none is fine
  docs         documents of the project, by name; those that don't exist are left out
  every-shard  globs of files each part gets when a big lens is split
  shard        `never` keeps the lens in one piece

A `## Walk` section lists what the reviewer must go through one by one. `prepare.py` finds the places, so none depends on
the reviewer noticing it. Each item is one line; without a glob it looks in the files the lens reads:

  - **Name**: `regular expression` in `glob` — the question to answer at every place
"""
import pathlib
import re

from kit import CORE, RULES, KitError, Project, matcher

FIELD = re.compile(r"^([a-z-]+):\s*(.*)$")
FIELDS = {
    "lens", "applies-to", "skips", "searches", "needs", "rules", "app-rules", "docs", "every-shard", "shard", "replaces"
}
WALK = re.compile(r"^## Walk\n(.*?)(?=^## |\Z)", re.M | re.S)
WALK_ITEM = re.compile(r"- \*\*(.+?)\*\*: `([^`]+)`(?: in `([^`]+)`)? — (.+)")
# Where a pack and a project keep what they add to the review.
IN_PACK = "skills/review"
IN_PROJECT = ".claude/review"


def front_matter(file: pathlib.Path) -> "tuple[dict[str, list[str]], str]":
    """The fields and the text under them."""
    lines = file.read_text().splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        raise KitError(f"{file} has no front matter")
    end = lines.index("---", 1)
    fields = {}
    for line in lines[1:end]:
        match = FIELD.match(line)
        if match:
            values = match.group(2).strip("[]").split(",")
            fields[match.group(1)] = [value.strip().strip("\"'") for value in values if value.strip()]
    return fields, "\n".join(lines[end + 1:]).strip() + "\n"


class Lens:
    def __init__(self, name: str) -> None:
        self.name = name
        self.parts: "list[tuple[pathlib.Path, dict[str, list[str]], str]]" = []

    def values(self, field: str) -> "list[str]":
        """A field of every part, each value once."""
        return list(dict.fromkeys(value for _, fields, _ in self.parts for value in fields.get(field, [])))

    def reads(self, files: "list[str]") -> "list[str]":
        found = set()
        for _, fields, _ in self.parts:
            applies, skips = matcher(fields.get("applies-to", [])), matcher(fields.get("skips", []))
            found.update(file for file in files if applies.match(file) and not skips.match(file))
        return [file for file in files if file in found]

    def searches(self, files: "list[str]") -> "list[str]":
        pattern, reads = matcher(self.values("searches")), set(self.reads(files))
        return [file for file in files if pattern.match(file) and file not in reads]

    def walks(self) -> "list[tuple[str, re.Pattern[str], str | None, str]]":
        """What to go through one by one: its name, how to find the places, where, and the question."""
        found = []
        for file, _, text in self.parts:
            for section in WALK.findall(text):
                for line in filter(None, section.splitlines()):
                    item = WALK_ITEM.fullmatch(line)
                    if not item:
                        raise KitError(f"{file}: can't read this line of Walk: {line}")
                    name, pattern, glob, question = item.groups()
                    try:
                        found.append((name, re.compile(pattern, re.M), glob, question))
                    except re.error as error:
                        raise KitError(f"{file}: the pattern of {name} is wrong: {error}")
        return found

    def missing(self, root: pathlib.Path) -> "str | None":
        """Why the lens can't run here."""
        needs = self.values("needs")
        if needs and not any((root / path).exists() for path in needs):
            return f"the project has no {' or '.join(needs)}"
        return None


def review_folders(project: Project) -> "list[pathlib.Path]":
    return [*(pack / IN_PACK for pack in project.folders), project.root / IN_PROJECT]


def load(project: Project) -> "dict[str, Lens]":
    lenses: "dict[str, Lens]" = {}
    for folder in review_folders(project):
        for file in sorted((folder / "lenses").glob("*.md")):
            fields, text = front_matter(file)
            unknown = sorted(set(fields) - FIELDS)
            if unknown:
                raise KitError(f"{file}: unknown field {', '.join(unknown)}")
            if file.stem not in lenses or fields.get("replaces") == ["true"]:
                lenses[file.stem] = Lens(file.stem)
            lenses[file.stem].parts.append((file, fields, text))
    return lenses


def own_rules(project: Project) -> "list[pathlib.Path]":
    """The project's own rule files, without the copies of the packs' rules."""
    folder, copies = project.root / RULES, project.rule_copies()
    # `rglob` doesn't follow linked folders in the Python versions we support; make sure of it.
    return sorted(
        file
        for file in folder.rglob("*.md")
        if file.relative_to(folder).as_posix() not in copies and project.kit not in file.resolve().parents
    )


def rule_files(project: Project, lenses: "list[Lens]") -> "list[pathlib.Path]":
    found = []
    own = own_rules(project)
    for lens in lenses:
        for name in lens.values("rules"):
            places = [folder / "rules" / name for folder in project.folders if (folder / "rules" / name).is_file()]
            places = places or [file for file in own if file.name == name]
            if not places:
                raise KitError(f"lens `{lens.name}` names the rule file {name}, and neither a pack nor the project has it")
            found.append(places[0])
        pattern = matcher(lens.values("app-rules"))
        found += [file for file in own if pattern.match(file.name)]
    return list(dict.fromkeys(found))


def documents(project: Project, lenses: "list[Lens]") -> "list[pathlib.Path]":
    folders = [project.root / folder for folder in project.settings.get("docs", [".", "docs"])]
    found = []
    for name in dict.fromkeys(name for lens in lenses for name in lens.values("docs")):
        found += [folder / name for folder in folders if (folder / name).is_file()][:1]
    return [file.resolve() for file in found]


def examples(project: Project, lenses: "list[Lens]") -> "list[tuple[str, str]]":
    names = {lens.name for lens in lenses}
    found = []
    for folder in review_folders(project):
        for file in sorted((folder / "examples").glob("*.md")):
            fields, text = front_matter(file)
            if names & set(fields.get("lenses", [])):
                found.append((f"examples/{file.name}", text))
    return found


def guide(project: Project, lenses: "list[Lens]") -> str:
    """Everything a reviewer has to know, in one text: opening ten files takes ten times the calls."""
    pieces = [("principles.md", (project.kit / CORE / IN_PACK / "principles.md").read_text())]
    for lens in lenses:
        pieces += [(f"lens {lens.name}, from {file.parents[3].name}", WALK.sub("", text)) for file, _, text in lens.parts]
    for file in rule_files(project, lenses):
        text = file.read_text()
        pieces.append((file.name, front_matter(file)[1] if text.startswith("---\n") else text))
    pieces += examples(project, lenses)
    return "\n".join(f"===== {title} =====\n\n{text.strip()}\n" for title, text in pieces)
