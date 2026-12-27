"""Checks `prepare.py` on a small made-up kit and project. Usage: python3 -I test_prepare.py"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

CORE = pathlib.Path(__file__).resolve().parents[3]

LENS = """---
lens: {name}
rules: [{rules}]
applies-to: [{applies}]
{more}---
# {title}
"""


class PrepareTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        place = pathlib.Path(folder.name).resolve()
        self.kit, self.root = place / "kit", place / "project"
        for part in ("scripts", "skills/review/scripts"):
            shutil.copytree(CORE / part, self.kit / "core" / part)
        self.put(self.kit, "core/pack.json", json.dumps({"extensions": ["md", "json"], "ignore": [".git"]}))
        self.put(self.kit, "core/skills/review/principles.md", "PRINCIPLES\n")
        self.lens("core", "docs", "DOCS LENS", '"**/*.md", ".claude/*.json"')
        self.pack("lang", {
            "extensions": ["lang"], "ignore": ["build"], "unread": ["**/*.gen.lang"], "declares": r"\btype\s+(\w+)",
            "tools": {"todo": {"files": ["**/*.lang"], "run": ["grep", "-Hn", "TODO", "{files}"]}},
        })
        self.put(self.kit, "lang/rules/style.md", "---\npaths:\n  - \"**\"\n---\nSTYLE RULE\n")
        self.lens("lang", "structure", "LANG STRUCTURE", '"**/*.lang"', rules="style.md")
        self.put(self.kit, "lang/skills/review/examples/01-one.md", "---\nlenses: [structure]\n---\nAN EXAMPLE\n")
        self.pack("arch", {"needs": ["lang"]})
        self.put(self.kit, "arch/rules/layers.md", "LAYERS RULE\n")
        self.lens("arch", "structure", "ARCH STRUCTURE", '"**/*.lang"', rules="layers.md")

        self.settings({"packs": ["arch"]})
        self.put(self.root, "src/a.lang", "type Apple\n")
        self.put(self.root, "src/b.lang", "uses Apple\n")
        self.put(self.root, "src/c.gen.lang", "generated\n")
        self.put(self.root, "build/d.lang", "built\n")

    @staticmethod
    def put(folder: pathlib.Path, name: str, text: str) -> None:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)

    def pack(self, name: str, content: dict) -> None:
        self.put(self.kit, f"{name}/pack.json", json.dumps({"description": name, **content}))

    def lens(self, pack: str, name: str, title: str, applies: str, rules: str = "", more: str = "") -> None:
        text = LENS.format(name=name, title=title, applies=applies, rules=rules, more=more)
        self.put(self.kit, f"{pack}/skills/review/lenses/{name}.md", text)

    def settings(self, content: dict) -> None:
        self.put(self.root, ".claude/kit.json", json.dumps(content))

    def prepare(self, *arguments: str, status: int = 0) -> str:
        script = self.kit / "core/skills/review/scripts/prepare.py"
        run = subprocess.run([sys.executable, "-I", str(script), *arguments], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(run.returncode, status, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def desk(self, name: str) -> str:
        return (self.root / ".claude/review/.scope" / name).read_text()

    def git(self, *arguments: str) -> None:
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run(["git", *identity, *arguments], cwd=self.root, check=True, capture_output=True)

    def test_packs_add_up_to_one_lens(self) -> None:
        said = self.prepare("all", "--team")
        self.assertIn("packs: core, lang, arch", said)
        self.assertIn("TASK structure: 2 files", said)
        guide = self.desk("structure.guide-1.md")
        pieces = ["PRINCIPLES", "LANG STRUCTURE", "ARCH STRUCTURE", "STYLE RULE", "LAYERS RULE", "AN EXAMPLE"]
        self.assertEqual(sorted(pieces, key=guide.index), pieces)
        self.assertNotIn("paths:", guide)
        self.assertNotIn("DOCS LENS", guide)
        self.assertIn("DOCS LENS", self.desk("docs.guide-1.md"))

    def test_a_pack_nobody_chose_adds_nothing(self) -> None:
        self.settings({"packs": ["lang"]})
        self.prepare("all", "--team")
        self.assertNotIn("ARCH", self.desk("structure.guide-1.md"))

    def test_small_scope_gets_one_agent_with_every_lens(self) -> None:
        said = self.prepare("all")
        self.assertIn("ONE AGENT: lenses docs, structure", said)
        self.assertIn("src/a.lang", self.desk("one-agent.txt"))
        self.assertNotIn("build/d.lang", self.desk("one-agent.txt"))
        self.assertNotIn("c.gen.lang", self.desk("one-agent.txt"))

    def test_options_may_stand_anywhere(self) -> None:
        for arguments in (["--team", "paths", "src"], ["paths", "--team", "src"], ["paths", "src", "--team"]):
            self.assertIn("TASK structure: 2 files", self.prepare(*arguments))

    def test_project_adds_a_lens_or_replaces_one(self) -> None:
        text = LENS.format(name="structure", title="OWN", applies='"**/*.lang"', rules="own.md", more="{}")
        self.put(self.root, ".claude/review/lenses/structure.md", text.format(""))
        self.assertIn("neither a pack nor the project has it", self.prepare("all", status=2))
        self.put(self.root, ".claude/rules/own.md", "OWN RULE\n")
        self.prepare("all", "--team")
        guide = self.desk("structure.guide-1.md")
        self.assertTrue(all(piece in guide for piece in ("LANG STRUCTURE", "OWN RULE")))
        self.put(self.root, ".claude/review/lenses/structure.md", text.format("replaces: [true]\n"))
        self.prepare("all", "--team")
        self.assertNotIn("LANG STRUCTURE", self.desk("structure.guide-1.md"))

    def test_places_to_walk_are_found_by_the_script(self) -> None:
        lens = self.kit / "lang/skills/review/lenses/structure.md"
        text = lens.read_text()
        lens.write_text(text + """
## Walk

- **Apples**: `^\\s*\\w+ Apple$` — IS IT RIPE?
- **Notes**: `^NOTE.*$` in `notes/**/*.md` — IS IT TRUE?

## After
""")
        self.put(self.root, "src/a.lang", "type Apple\n  more\n")
        self.put(self.root, "src/b.lang", "\n\n  uses Apple\n")
        self.put(self.root, "notes/deep/n.md", "NOTE one\n")
        self.assertIn("; 3 places to walk", self.prepare("paths", "src", "--team"))
        self.assertIn("structure.walk.md", self.desk("structure.txt"))
        walk = self.desk("structure.walk.md")
        for piece in ("structure: Apples, 2 places\nIS IT RIPE?", "src/a.lang\n  1: type Apple more", "src/b.lang\n  3: uses Apple", "notes/deep/n.md\n  1: NOTE one"):
            self.assertIn(piece, walk)
        guide = self.desk("structure.guide-1.md")
        self.assertNotIn("IS IT RIPE?", guide)
        self.assertIn("## After", guide)
        lens.write_text(text + "\n## Walk\n\n- apples\n")
        self.assertIn("can't read this line of Walk: - apples", self.prepare("all", status=2))

    def test_what_has_to_be_put_right_stops_the_review(self) -> None:
        self.settings({"packs": ["go"]})
        self.assertIn("there is no pack `go`; the kit has arch, lang", self.prepare("all", status=2))
        self.settings({"packs": [], "tolls": {}})
        self.assertIn("unknown field tolls", self.prepare("all", status=2))
        (self.root / ".claude/kit.json").unlink()
        self.assertIn("setup skill", self.prepare("all", status=2))

    def test_copied_rules_are_not_reviewed_and_old_ones_are_named(self) -> None:
        self.put(self.root, ".claude/rules/lang/style.md", (self.kit / "lang/rules/style.md").read_text())
        self.put(self.root, ".claude/rules/lang/.from-kit.json", "{}")
        self.put(self.root, ".claude/rules/arch/layers.md", "CHANGED HERE\n")
        self.put(self.root, ".claude/rules/own.md", "OWN\n")
        said = self.prepare("all", "--team")
        self.assertIn("RULES EDITED: arch/layers.md:", said)
        self.assertNotIn("RULES OUTDATED", said)
        self.assertIn(".claude/rules/own.md", self.desk("docs.txt"))
        self.assertNotIn(".claude/rules/lang", self.desk("docs.txt"))
        (self.root / ".claude/rules/lang/style.md").unlink()
        self.assertIn("RULES OUTDATED: lang/style.md:", self.prepare("all"))

    def test_a_file_without_a_reader_stops_the_review(self) -> None:
        self.put(self.root, "data.json", "{}")
        self.assertIn("UNEXPECTED: nobody reads data.json", self.prepare("all", status=4))
        self.settings({"packs": ["arch"], "unread": ["data.json"]})
        self.prepare("all")
        self.settings({"packs": ["arch"], "ignore": ["data.json"]})
        self.prepare("all")

    def test_tools_are_inherited_changed_and_switched_off(self) -> None:
        self.put(self.root, "src/b.lang", "TODO\n")
        self.assertIn("todo: 3 files, 1 problems", self.prepare("all"))
        self.assertIn("todo: src/b.lang:1:TODO", self.desk("one-agent.tools.txt"))
        self.settings({"packs": ["arch"], "tools": {"todo": {"skips": ["src/b*", "**/*.gen.lang"]}}})
        self.assertIn("todo: 1 files, 0 problems, exit 1", self.prepare("all"))
        self.settings({"packs": ["arch"], "tools": {"todo": False}})
        self.assertNotIn("todo:", self.prepare("all"))
        self.settings({"packs": ["arch"], "tools": {"todo": {"run": ["no-such-program", "{files}"]}}})
        self.assertIn("DIDN'T RUN: todo", self.prepare("all", status=3))

    def test_changes_have_a_diff_and_related_files(self) -> None:
        self.git("init", "-b", "main")
        self.git("add", ".")
        self.git("commit", "-m", "first")
        self.assertIn("nothing to review", self.prepare("changes"))
        self.put(self.root, "src/a.lang", "type Apple\nmore\n")
        self.put(self.root, "src/new.lang", "new\n")
        self.prepare("changes")
        task = self.desk("one-agent.txt")
        review, related = task.split("# Related")
        self.assertIn("src/new.lang", review)
        self.assertNotIn("src/b.lang", review)
        self.assertIn("src/b.lang", related)
        self.assertIn("+more", self.desk("one-agent.diff"))
        (self.root / "src/b.lang").unlink()
        self.assertIn("deleted, look for what still uses them: src/b.lang", self.prepare("changes"))

    def test_without_git_the_last_review_is_the_base(self) -> None:
        self.assertIn("nothing to compare with", self.prepare("changes", status=2))
        self.prepare("mark")
        self.assertIn("nothing to review", self.prepare("changes"))

    def test_a_big_lens_is_split_and_a_long_guide_is_cut(self) -> None:
        for number in range(120):
            self.put(self.root, f"src/many{number}.lang", "x\n")
        self.put(self.kit, "lang/rules/style.md", "a long rule\n" * 10_000)
        said = self.prepare("all")
        self.assertIn("TEAM", said)
        self.assertIn("TASK structure-3", said)
        self.assertIn("structure-1.guide-3.md", self.desk("structure-1.txt"))
        self.assertLessEqual(len(self.desk("structure-1.guide-1.md").encode()), 60_000)

    def test_eval_copies_the_cases_and_hides_the_answers(self) -> None:
        self.put(self.kit, "arch/skills/review/evals/cases/01/a.lang", "bad\n")
        self.put(self.kit, "arch/skills/review/evals/cases/02/b.lang", "good\n")
        self.put(self.kit, "arch/skills/review/evals/answers.json", "SECRET")
        said = self.prepare("eval", "01")
        self.assertIn(f"EVALS: {self.kit}/arch/skills/review/evals", said)
        self.assertIn(".claude/review/.scope/cases/01/a.lang", self.desk("one-agent.txt"))
        self.assertNotIn("cases/02", self.desk("one-agent.txt"))
        everything = "".join(file.read_text() for file in (self.root / ".claude/review/.scope").rglob("*") if file.is_file())
        self.assertNotIn("SECRET", everything)

    def test_fix_runs_only_tools_that_have_one(self) -> None:
        tool = {"files": ["**/*.lang"], "run": ["true"], "fix": ["touch", "fixed"]}
        self.settings({"packs": ["arch"], "tools": {"fixer": tool}})
        said = self.prepare("fix", "src")
        self.assertIn("fixer:", said)
        self.assertNotIn("todo:", said)
        self.assertTrue((self.root / "fixed").exists())


if __name__ == "__main__":
    unittest.main()
