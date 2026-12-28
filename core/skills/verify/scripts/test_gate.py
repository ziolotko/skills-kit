"""Checks `gate.py` on a small made-up kit and project. Usage: python3 -I test_gate.py"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

CORE = pathlib.Path(__file__).resolve().parents[3]


class GateTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.place = pathlib.Path(folder.name).resolve()
        self.kit, self.root, self.lib = self.place / "kit", self.place / "app", self.place / "lib"
        for part in ("scripts", "skills/verify"):
            shutil.copytree(CORE / part, self.kit / "core" / part)
        self.put(self.kit / "core/pack.json", json.dumps({"extensions": ["lang"], "ignore": [".git"]}))
        self.put(self.root / "a.lang", "fine\n")
        self.put(self.root / "notes.md", "notes\n")
        self.put(self.lib / "b.lang", "fine\n")
        self.settings()

    @staticmethod
    def put(file: pathlib.Path, text: str) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def settings(self, **more: object) -> None:
        check = "import sys; sys.exit('BUG' in open('a.lang').read())"
        verify = {
            "gate": ["**/*.lang"], "secrets": False, "beside": ["../lib"],
            "steps": [{"name": "Tests", "run": [sys.executable, "-c", check]}],
        }
        self.put(self.root / ".claude/kit.json", json.dumps({"packs": [], "verify": {**verify, **more}}))

    def script(self, name: str, *arguments: str, text: str = "", start: "pathlib.Path | None" = None) -> str:
        environment = {**os.environ, "HOME": str(self.place / "home"), "CLAUDE_PROJECT_DIR": str(start or self.root)}
        run = subprocess.run(
            [sys.executable, "-I", str(self.kit / "core/skills/verify/scripts" / name), *arguments],
            input=text, cwd=start or self.root, capture_output=True, text=True, env=environment,
        )
        if name == "gate.py":
            self.assertEqual(run.returncode, 0, run.stderr)
        return run.stdout

    def hook(self, moment: str, start: "pathlib.Path | None" = None, session: str = "one", **event: object) -> dict:
        event = {"session_id": session, "cwd": str(start or self.root), **event}
        said = self.script("gate.py", moment, text=json.dumps(event), start=start)
        return json.loads(said) if said else {}

    def test_a_turn_that_changes_nothing_it_covers_ends(self) -> None:
        self.hook("prompt")
        self.assertEqual(self.hook("stop"), {})
        self.put(self.root / "notes.md", "more\n")
        self.assertEqual(self.hook("stop"), {})

    def test_changed_code_needs_a_passed_verify(self) -> None:
        self.hook("prompt")
        self.put(self.root / "a.lang", "newer\n")
        said = self.hook("stop")
        self.assertEqual(said["decision"], "block")
        self.assertIn("a.lang", said["reason"])
        self.script("verify.py")
        self.assertEqual(self.hook("stop"), {})
        self.hook("prompt")
        self.assertEqual(self.hook("stop"), {})

    def test_an_edit_after_the_verify_needs_another_one(self) -> None:
        self.hook("prompt")
        self.put(self.root / "a.lang", "newer\n")
        self.script("verify.py")
        self.put(self.root / "a.lang", "newest\n")
        self.assertEqual(self.hook("stop")["decision"], "block")

    def test_a_failed_verify_is_not_a_pass(self) -> None:
        self.hook("prompt")
        self.put(self.root / "a.lang", "BUG\n")
        self.hook("stop")
        self.script("verify.py")
        self.assertIn("failed", self.hook("stop")["reason"])
        said = self.hook("stop")
        self.assertNotIn("decision", said)
        self.assertIn("Not verified: app (a.lang). Last verify on this code: failed", said["systemMessage"])

    def test_an_agent_that_stops_half_way_is_let_go_and_the_author_told(self) -> None:
        self.hook("prompt")
        self.put(self.root / "a.lang", "half\n")
        self.assertIn("decision", self.hook("stop"))
        self.assertIn("Last verify on this code: none", self.hook("stop")["systemMessage"])
        self.hook("prompt")
        self.assertEqual(self.hook("stop"), {})

    def test_waiting_for_a_running_verify_is_fine_and_not_forgotten(self) -> None:
        self.hook("prompt")
        self.put(self.root / "a.lang", "newer\n")
        running = [{"type": "shell", "status": "running", "command": "python3 -I /kit/verify.py"}]
        self.assertEqual(self.hook("stop", background_tasks=running), {})
        self.hook("prompt")
        self.assertEqual(self.hook("stop")["decision"], "block")

    def test_an_interrupted_turn_is_not_forgotten(self) -> None:
        self.hook("prompt")
        self.put(self.root / "a.lang", "newer\n")
        self.hook("prompt")
        self.assertEqual(self.hook("stop")["decision"], "block")

    def test_a_library_beside_and_deleted_files_count(self) -> None:
        self.hook("prompt")
        self.put(self.lib / "b.lang", "newer\n")
        self.assertIn("../lib/b.lang", self.hook("stop")["reason"])
        self.script("verify.py")
        self.assertEqual(self.hook("stop"), {})
        self.hook("prompt")
        (self.lib / "b.lang").unlink()
        self.assertIn("../lib/b.lang", self.hook("stop")["reason"])

    def test_a_weaker_check_is_a_change_too(self) -> None:
        self.hook("prompt")
        self.settings(steps=[{"name": "Tests", "run": ["true"]}])
        self.assertIn(".claude/kit.json", self.hook("stop")["reason"])

    def test_an_edit_from_a_session_started_elsewhere_counts_for_that_session_only(self) -> None:
        for session in ("one", "two"):
            self.hook("prompt", self.place, session)
        self.put(self.root / "a.lang", "newer\n")
        self.hook("edit", self.place, "one", tool_input={"file_path": str(self.root / "a.lang")})
        self.hook("edit", self.place, "two", tool_input={"file_path": str(self.root / "notes.md")})
        self.assertEqual(self.hook("stop", self.place, "one")["decision"], "block")
        self.assertEqual(self.hook("stop", self.place, "two"), {})

    def test_what_changed_between_turns_is_not_this_sessions_work(self) -> None:
        self.hook("prompt")
        self.hook("stop")
        self.put(self.root / "a.lang", "by hand\n")
        self.hook("prompt")
        self.assertEqual(self.hook("stop"), {})

    def test_it_ends_even_when_every_verify_is_followed_by_an_edit(self) -> None:
        self.hook("prompt")
        blocks = 0
        for number in range(6):
            self.put(self.root / "a.lang", f"{number}\n")
            blocks += "decision" in self.hook("stop")
        self.assertEqual(blocks, 4)

    def test_a_project_without_a_gate_is_left_alone(self) -> None:
        self.settings(gate=[])
        self.hook("prompt")
        self.put(self.root / "a.lang", "newer\n")
        self.assertEqual(self.hook("stop"), {})
        self.assertEqual(self.hook("stop", self.place), {})

    def test_a_broken_project_does_not_break_the_session(self) -> None:
        self.put(self.root / ".claude/kit.json", "{")
        self.assertIn("nothing was checked", self.hook("prompt")["systemMessage"])

    def test_a_commit_does_not_undo_a_pass_and_a_change_during_verify_does(self) -> None:
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
        subprocess.run([*git, "init", "-q"], cwd=self.root, check=True)
        self.hook("prompt")
        self.put(self.root / "a.lang", "newer\n")
        self.script("verify.py")
        subprocess.run([*git, "add", "-A"], cwd=self.root, check=True)
        subprocess.run([*git, "commit", "-qm", "x"], cwd=self.root, check=True)
        self.assertEqual(self.hook("stop"), {})
        self.settings(steps=[{"name": "Tests", "run": [sys.executable, "-c", "open('a.lang', 'a').write('x')"]}])
        self.assertIn("files changed while it ran", self.script("verify.py"))


if __name__ == "__main__":
    unittest.main()
