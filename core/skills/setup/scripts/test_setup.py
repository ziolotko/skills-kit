"""Checks `setup.py` on a small made-up kit and project. Usage: python3 -I test_setup.py"""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

CORE = pathlib.Path(__file__).resolve().parents[3]


class SetupTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        place = pathlib.Path(folder.name).resolve()
        self.kit, self.root = place / "kit", place / "project"
        shutil.copytree(CORE / "scripts", self.kit / "core/scripts")
        shutil.copytree(CORE / "skills/setup/scripts", self.kit / "core/skills/setup/scripts")
        self.pack("core", {})
        tool = {"files": ["**"], "run": ["no-such-program", "{files}"]}
        self.pack("lang", {"description": "a language", "detect": ["lang.mod"], "tools": {"check": tool}})
        self.pack("other", {"description": "another", "detect": ["other.mod"]})
        self.pack("arch", {"description": "layers", "needs": ["lang"], "ask": "Layers?"})
        (self.kit / "lang/rules").mkdir()
        (self.kit / "lang/rules/style.md").write_text("RULE")
        self.copy = self.root / ".claude/rules/lang/style.md"
        (self.root / "server").mkdir(parents=True)
        (self.root / "server/lang.mod").touch()

    def pack(self, name: str, content: dict) -> None:
        (self.kit / name).mkdir(parents=True, exist_ok=True)
        (self.kit / name / "pack.json").write_text(json.dumps(content))

    def setup(self, *arguments: str, status: int = 0, kit: "pathlib.Path | None" = None) -> str:
        script = (kit or self.kit) / "core/skills/setup/scripts/setup.py"
        run = subprocess.run([sys.executable, "-I", str(script), *arguments], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(run.returncode, status, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def test_look_finds_packs_and_changes_nothing(self) -> None:
        said = self.setup("look")
        self.assertIn("FITS: lang: a language; found server/lang.mod", said)
        self.assertIn("ASK: arch (needs lang): Layers?", said)
        self.assertIn("doesn't fit: other", said)
        self.assertFalse((self.root / ".claude").exists())

    def test_apply_writes_settings_copies_rules_and_names_what_is_missing(self) -> None:
        said = self.setup("apply", "arch")
        self.assertEqual(json.loads((self.root / ".claude/kit.json").read_text()), {"packs": ["arch"]})
        self.assertEqual(self.copy.read_text(), "RULE")
        self.assertFalse(self.copy.parent.is_symlink())
        self.assertFalse((self.root / ".claude/rules/arch").exists())
        self.assertIn("NOT INSTALLED: no-such-program", said)

    def test_again_keeps_the_authors_changes(self) -> None:
        self.setup("apply", "lang")
        settings = {"packs": ["lang"], "tools": {"check": False}, "ignore": ["old"]}
        (self.root / ".claude/kit.json").write_text(json.dumps(settings))
        self.assertIn("left as it is", self.setup("apply", "lang"))
        self.assertIn("added other", self.setup("apply", "other"))
        now = json.loads((self.root / ".claude/kit.json").read_text())
        self.assertEqual(now, {**settings, "packs": ["lang", "other"]})

    def test_own_files_are_reported_and_left_alone(self) -> None:
        (self.root / ".claude/rules/lang").mkdir(parents=True)
        (self.root / ".claude/rules/lang/style.md").write_text("OWN")
        said = self.setup("apply", "lang")
        self.assertIn("EDITED: .claude/rules/lang/style.md", said)
        self.assertEqual(self.copy.read_text(), "OWN")

    def test_a_rule_of_the_same_name_elsewhere_is_a_double(self) -> None:
        (self.root / ".claude/rules/old").mkdir(parents=True)
        (self.root / ".claude/rules/old/style.md").write_text("OLD")
        said = self.setup("apply", "lang")
        self.assertIn("DOUBLE: .claude/rules/old/style.md", said)
        self.assertNotIn("DOUBLE: .claude/rules/lang", said)

    def test_the_kits_changes_arrive_and_edits_made_here_stay(self) -> None:
        rules = self.kit / "lang/rules"
        (rules / "names.md").write_text("NAMES")
        (rules / "gone.md").write_text("GONE")
        self.setup("apply", "lang")
        (self.copy.parent / "own.md").write_text("OWN")
        (self.copy.parent / "names.md").write_text("EDITED HERE")
        (rules / "style.md").write_text("NEW RULE")
        (rules / "names.md").write_text("NEW NAMES")
        (rules / "gone.md").unlink()
        self.assertIn("OUTDATED: .claude/rules/lang/style.md", self.setup("look"))
        self.assertEqual(self.copy.read_text(), "RULE")

        said = self.setup("apply")
        self.assertIn("brought up to the kit: gone.md, style.md", said)
        self.assertIn("EDITED: .claude/rules/lang/names.md", said)
        self.assertEqual(self.copy.read_text(), "NEW RULE")
        self.assertEqual((self.copy.parent / "names.md").read_text(), "EDITED HERE")
        self.assertEqual((self.copy.parent / "own.md").read_text(), "OWN")
        self.assertFalse((self.copy.parent / "gone.md").exists())

        (self.copy.parent / "names.md").unlink()
        self.assertIn("brought up to the kit: names.md", self.setup("apply"))
        self.assertNotIn("brought up", self.setup("apply"))

    def test_a_session_start_refreshes_without_a_word(self) -> None:
        self.assertEqual(self.setup("refresh"), "")
        self.assertFalse((self.root / ".claude").exists())
        self.setup("apply", "lang")
        (self.kit / "lang/rules/style.md").write_text("NEW RULE")
        (self.kit / "lang/rules/more.md").write_text("MORE")
        self.assertEqual(self.setup("refresh"), "")
        self.assertEqual(self.copy.read_text(), "NEW RULE")
        self.assertEqual((self.copy.parent / "more.md").read_text(), "MORE")
        shutil.rmtree(self.copy.parent)
        self.assertEqual(self.setup("refresh"), "")
        self.assertEqual(self.copy.read_text(), "NEW RULE")
        self.copy.write_text("EDITED HERE")
        self.assertIn("lang/style.md was edited in this project", self.setup("refresh"))
        self.assertEqual(self.copy.read_text(), "EDITED HERE")
        (self.root / ".claude/kit.json").write_text("{")
        self.assertIn("couldn't refresh", self.setup("refresh"))

    def test_git_sees_the_authors_rules_and_not_the_copies(self) -> None:
        self.setup("apply", "lang")
        (self.copy.parent / "own.md").write_text("OWN")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        listing = ["git", "ls-files", "--others", "--exclude-standard", ".claude/rules"]
        seen = subprocess.run(listing, cwd=self.root, check=True, capture_output=True, text=True).stdout
        self.assertEqual(seen.split(), [".claude/rules/lang/own.md"])

    def test_nothing_is_written_outside_the_project(self) -> None:
        place = self.root.parent / "elsewhere"
        place.mkdir()
        (self.root / ".claude").mkdir()
        (self.root / ".claude/rules").symlink_to(place, target_is_directory=True)
        self.assertIn("leads out of the project", self.setup("apply", "lang", status=2))
        self.assertEqual(list(place.iterdir()), [])

    def test_a_link_of_an_earlier_setup_becomes_copies(self) -> None:
        self.copy.parent.parent.mkdir(parents=True)
        self.copy.parent.symlink_to(self.kit / "lang/rules", target_is_directory=True)
        self.setup("apply", "lang")
        self.assertFalse(self.copy.parent.is_symlink())
        self.assertEqual(self.copy.read_text(), "RULE")
        self.assertEqual((self.kit / "lang/rules/style.md").read_text(), "RULE")

    def test_links_to_other_places_are_left_alone(self) -> None:
        place = self.root.parent / "elsewhere"
        place.mkdir()
        (place / "style.md").write_text("ELSEWHERE")
        self.copy.parent.parent.mkdir(parents=True)
        self.copy.parent.symlink_to(place, target_is_directory=True)
        self.assertIn("IN THE WAY: .claude/rules/lang", self.setup("apply", "lang"))
        self.copy.parent.unlink()
        self.copy.parent.mkdir()
        self.copy.symlink_to(place / "style.md")
        self.assertIn("EDITED: .claude/rules/lang/style.md", self.setup("apply"))
        self.assertEqual((place / "style.md").read_text(), "ELSEWHERE")

    def test_the_record_can_name_only_rule_files(self) -> None:
        self.setup("apply", "lang")
        (self.copy.parent / ".from-kit.json").write_text(json.dumps({"../../../server/lang.mod": "0"}))
        self.assertIn("isn't the name of a rule file", self.setup("apply", status=2))
        self.assertTrue((self.root / "server/lang.mod").exists())

    def test_an_unknown_pack_writes_nothing(self) -> None:
        self.assertIn("there is no pack `go`", self.setup("apply", "go", status=2))
        self.assertFalse((self.root / ".claude").exists())

    def test_an_installed_kit_copies_its_own_rules(self) -> None:
        installed = self.root.parent / "plugins/cache/skills-kit/kit/1.0"
        shutil.copytree(self.kit, installed)
        (installed / "lang/rules/style.md").write_text("INSTALLED")
        self.setup("apply", "lang", kit=installed)
        self.assertEqual(self.copy.read_text(), "INSTALLED")


if __name__ == "__main__":
    unittest.main()
