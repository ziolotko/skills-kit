"""Checks `create.py` on a small made-up kit and project. Usage: python3 -I test_create.py"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

CORE = pathlib.Path(__file__).resolve().parents[3]
GOOD = "---\nname: {name}\ndescription: Does it. Use when asked to.\n---\n\nDo it.\n"


class CreateTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        place = pathlib.Path(folder.name).resolve()
        self.kit, self.root, self.home = place / "kit", place / "project", place / "home"
        shutil.copytree(CORE / "scripts", self.kit / "core/scripts")
        shutil.copytree(CORE / "skills/create/scripts", self.kit / "core/skills/create/scripts")
        self.put("core/pack.json", "{}")
        self.put("lang/pack.json", "{}")
        self.put(".claude-plugin/plugin.json", '{\n  "name": "sk",\n  "skills": ["./core/skills"],\n  "agents": []\n}\n')
        self.put("core/skills/review/SKILL.md", GOOD.format(name="review"))
        # What a pack adds to a skill: no SKILL.md, so no skill.
        self.put("lang/skills/review/lenses/one.md", "")
        self.root.mkdir()
        self.home.mkdir()

    def put(self, name: str, text: str) -> None:
        (self.kit / name).parent.mkdir(parents=True, exist_ok=True)
        (self.kit / name).write_text(text)

    def create(self, *arguments: str, status: int = 0) -> str:
        script = self.kit / "core/skills/create/scripts/create.py"
        run = subprocess.run(
            [sys.executable, "-I", str(script), *arguments],
            cwd=self.root, env={**os.environ, "HOME": str(self.home)}, capture_output=True, text=True,
        )
        self.assertEqual(run.returncode, status, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def plugin(self) -> dict:
        return json.loads((self.kit / ".claude-plugin/plugin.json").read_text())

    def test_list_names_the_skills_of_every_place(self) -> None:
        for folder, name in ((self.root, "mine"), (self.home, "personal-one")):
            (folder / ".claude/skills" / name).mkdir(parents=True)
            (folder / ".claude/skills" / name / "SKILL.md").write_text(GOOD.format(name=name))
        said = self.create("list")
        self.assertIn("review (core): Does it.", said)
        self.assertIn("mine (project)", said)
        self.assertIn("personal-one (personal)", said)
        self.assertNotIn("(lang)", said)

    def test_new_in_core_has_everything_to_fill_in(self) -> None:
        self.create("new", "verify", "--in", "core")
        self.assertIn("name: verify", (self.kit / "core/skills/verify/SKILL.md").read_text())
        self.assertEqual(self.plugin()["skills"], ["./core/skills"])
        self.assertIn("PROBLEM: not filled in", self.create("check", "verify", status=1))

    def test_the_first_skill_of_a_pack_is_registered_once(self) -> None:
        self.create("new", "new-client", "--in", "lang")
        self.create("new", "new-feature", "--in", "lang")
        self.assertEqual(self.plugin(), {"name": "sk", "skills": ["./core/skills", "./lang/skills"], "agents": []})

    def test_new_in_the_project_leaves_the_kit_alone(self) -> None:
        self.create("new", "strings", "--in", "project")
        self.assertTrue((self.root / ".claude/skills/strings/SKILL.md").is_file())
        self.assertEqual(self.plugin()["skills"], ["./core/skills"])

    def test_new_refuses_a_taken_or_wrong_name_and_an_unknown_place(self) -> None:
        self.assertIn("already a skill `review` (core)", self.create("new", "review", "--in", "project", status=2))
        self.assertIn("lowercase words", self.create("new", "Verify It", "--in", "core", status=2))
        self.assertIn("there is no place `go`", self.create("new", "verify", "--in", "go", status=2))
        self.assertFalse((self.root / ".claude").exists())

    def test_check_passes_a_good_skill(self) -> None:
        self.assertIn("nothing to put right", self.create("check", "review"))
        self.assertIn("there is no skill `none`", self.create("check", "none", status=2))

    def test_check_finds_what_a_script_can_see(self) -> None:
        body = "\n".join([
            "---", "name: other", "description: Does it.", "---",
            "Run `scripts/gone.py`, ${CLAUDE_PLUGIN_ROOT}/core/skills/review/SKILL.md",
            "and ${CLAUDE_PLUGIN_ROOT}/core/scripts/gone.py.", *["line"] * 150,
        ])
        self.put("lang/skills/bad/SKILL.md", body)
        self.put("lang/skills/bad/scripts/work.py", "")
        said = self.create("check", "bad", status=1)
        for problem in (
            "`name` is `other`", "Use when", "152 lines", "names scripts/gone.py", "names core/scripts/gone.py",
            "another skill's folder: core/skills/review/SKILL.md", "isn't in .claude-plugin/plugin.json", "no test",
        ):
            self.assertIn(problem, said)


if __name__ == "__main__":
    unittest.main()
