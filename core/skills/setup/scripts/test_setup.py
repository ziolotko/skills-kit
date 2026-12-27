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

    def test_apply_writes_settings_links_rules_and_names_what_is_missing(self) -> None:
        said = self.setup("apply", "arch")
        self.assertEqual(json.loads((self.root / ".claude/kit.json").read_text()), {"packs": ["arch"]})
        self.assertEqual((self.root / ".claude/rules/lang/style.md").read_text(), "RULE")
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
        self.assertIn("IN THE WAY: .claude/rules/lang", said)
        self.assertIn("DOUBLE: .claude/rules/lang/style.md", said)
        self.assertEqual((self.root / ".claude/rules/lang/style.md").read_text(), "OWN")

    def test_an_unknown_pack_writes_nothing(self) -> None:
        self.assertIn("there is no pack `go`", self.setup("apply", "go", status=2))
        self.assertFalse((self.root / ".claude").exists())

    def test_an_installed_copy_links_to_the_real_kit(self) -> None:
        plugins = self.root.parent / "plugins"
        installed = plugins / "cache/skills-kit/kit/1.0"
        shutil.copytree(self.kit, installed)
        self.assertIn("STOP: can't find where the kit was installed from", self.setup("look", status=2, kit=installed))
        known = {"skills-kit": {"installLocation": str(self.kit)}}
        (plugins / "known_marketplaces.json").write_text(json.dumps(known))
        self.setup("apply", "lang", kit=installed)
        self.assertEqual((self.root / ".claude/rules/lang").resolve(), self.kit / "lang/rules")


if __name__ == "__main__":
    unittest.main()
