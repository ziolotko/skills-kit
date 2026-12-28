"""Checks `verify.py` on a small made-up kit and project. Usage: python3 -I test_verify.py"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

CORE = pathlib.Path(__file__).resolve().parents[3]
TODO_LINTER = "import sys; bad = [f for f in sys.argv[1:] if 'TODO' in open(f).read()]; print(*bad); sys.exit(bool(bad))"
IDENTITY = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]


def step(name: str, code: str, **more: str) -> dict:
    return {"name": name, "run": [sys.executable, "-c", code], **more}


class VerifyTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.place = pathlib.Path(folder.name).resolve()
        self.kit, self.root, self.lib = self.place / "kit", self.place / "apps/app", self.place / "lib"
        for part in ("scripts", "skills/verify"):
            shutil.copytree(CORE / part, self.kit / "core" / part)
        tools = {"todo": {"files": ["**/*.lang"], "run": [sys.executable, "-c", TODO_LINTER, "{files}"]}}
        self.put(self.kit / "core/pack.json", json.dumps({"extensions": ["lang", "json"], "ignore": [".git"], "tools": tools}))
        self.put(self.root / "a.lang", "fine\n")
        self.put(self.root / ".gitignore", "secret\n")
        self.put(self.lib / "lib.txt", "library\n")

    @staticmethod
    def put(file: pathlib.Path, text: str) -> None:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def settings(self, *steps: dict, **more: object) -> None:
        verify = {"secrets": False, **{key: more.pop(key) for key in ("beside", "secrets") if key in more}}
        self.put(self.root / ".claude/kit.json", json.dumps({"packs": [], "verify": {**verify, "steps": list(steps)}, **more}))

    def commit(self, *roots: pathlib.Path) -> None:
        for root in roots:
            for arguments in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
                subprocess.run(["git", *IDENTITY, *arguments], cwd=root, check=True, capture_output=True)

    def verify(self, *arguments: str, status: int = 0, **environment: str) -> str:
        script = self.kit / "core/skills/verify/scripts/verify.py"
        run = subprocess.run(
            [sys.executable, "-I", str(script), *arguments], cwd=self.root, capture_output=True, text=True,
            env={**os.environ, "HOME": str(self.place / "home"), **environment},
        )
        self.assertEqual(run.returncode, status, run.stdout + run.stderr)
        return run.stdout + run.stderr

    def result(self) -> dict:
        return json.loads((self.root / ".claude/verify/result.json").read_text())

    def test_committed_code_is_checked_in_a_copy_with_what_is_beside_it(self) -> None:
        self.put(self.root / "secret", "not in git\n")
        self.settings(
            step(
                "Tests",
                "import os; open('../../lib/lib.txt'); assert not os.path.exists('secret'); print(os.getcwd())",
            ),
            beside=["../../lib"],
        )
        self.commit(self.root, self.lib)
        self.assertIn("RESULT: PASSED\n", self.verify("--clean"))
        result = self.result()
        self.assertEqual((result["result"], result["clean"], sorted(result["commits"])), ("passed", True, ["app", "lib"]))
        log = (self.root / result["steps"][1]["log"]).read_text()
        self.assertIn(str(self.place / "home"), log)
        status = subprocess.run(["git", "status", "--porcelain"], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(status.stdout, "")

    def test_a_second_run_takes_the_new_commit_and_drops_leftovers(self) -> None:
        self.settings(
            step("Tests", "import os; print(open('a.lang').read()); assert not os.path.exists('left'); open('left', 'w')")
        )
        self.commit(self.root)
        self.verify()
        self.put(self.root / "a.lang", "newer\n")
        self.commit(self.root)
        self.verify()
        self.assertIn("newer", (self.root / ".claude/verify/1-tests.log").read_text())

    def test_uncommitted_work_is_checked_where_it_is_and_said(self) -> None:
        self.settings(step("Tests", "import os; print(os.getcwd())"), beside=["../../lib"])
        self.commit(self.root, self.lib)
        self.put(self.lib / "lib.txt", "changed\n")
        self.assertIn("RESULT: PASSED, with uncommitted changes", self.verify())
        self.assertEqual((self.result()["clean"], self.result()["uncommitted"]), (False, {"lib": ["lib.txt"]}))
        self.assertIn(str(self.root), (self.root / ".claude/verify/1-tests.log").read_text())
        self.assertIn("not everything is committed: lib: lib.txt", self.verify("--clean", status=2))

    def test_a_failed_step_fails_and_the_rest_is_skipped(self) -> None:
        self.settings(
            step("Build", "import sys; print('noise'); print('error: broken'); sys.exit(65)", shows="error:"),
            step("Tests", "raise SystemExit('must not run')"),
        )
        said = self.verify(status=1)
        self.assertIn("FAILED: Build", said)
        self.assertIn("exit status 65\n  error: broken\n", said)
        self.assertNotIn("noise", said)
        self.assertIn("SKIPPED: Tests", said)
        self.assertEqual([one["status"] for one in self.result()["steps"]], ["passed", "failed", "skipped"])

    def test_what_does_not_pass_names_its_guide_and_what_passes_does_not(self) -> None:
        self.settings(step("Build", "print(1)", kind="build"), step("Tests", "raise SystemExit(1)", kind="tests"))
        said = self.verify(status=1)
        guides = [line.split("what to do: ")[1] for line in said.splitlines() if "what to do: " in line]
        self.assertEqual([pathlib.Path(guide).name for guide in guides], ["tests.md"])
        self.assertTrue(pathlib.Path(guides[0]).is_file())
        self.settings(step("Tests", "print(1)", kind="testz"))
        self.assertIn("must be one of build, linters, secrets, tests", self.verify(status=2))

    def test_a_command_that_proves_nothing_does_not_pass(self) -> None:
        self.settings(step("Tests", "print('0 tests passed')", expects=r"[1-9]\d* tests passed"))
        self.assertIn("RESULT: DIDN'T RUN", self.verify(status=3))
        self.settings(step("Tests", "print('12 tests passed')", expects=r"[1-9]\d* tests passed"))
        self.verify()
        self.settings({"name": "Tests", "run": ["no-such-program"]})
        self.assertIn("can't start `no-such-program`", self.verify(status=3))

    def test_a_linter_fails_and_advice_does_not(self) -> None:
        self.settings(step("Tests", "print(1)"))
        self.put(self.root / "a.lang", "TODO\n")
        said = self.verify(status=1)
        self.assertIn("todo: a.lang", said)
        self.assertIn("SKIPPED: Tests", said)
        self.settings(step("Tests", "print(1)"), tools={"todo": {"advice": True}})
        self.assertIn("advice, todo: 1 lines to look at", self.verify())

    def test_a_linter_that_cannot_start_is_not_clean_code(self) -> None:
        self.settings(step("Tests", "print(1)"), tools={"todo": {"run": ["no-such-linter", "{files}"]}})
        self.assertIn("RESULT: DIDN'T RUN", self.verify(status=3))

    def test_an_old_result_does_not_outlive_a_run_that_breaks_off(self) -> None:
        self.settings(step("Tests", "print(1)"))
        self.verify()
        self.settings(step("Tests", "import os, signal; os.kill(os.getppid(), signal.SIGKILL)"))
        self.verify(status=-9)
        self.assertFalse((self.root / ".claude/verify/result.json").exists())

    def test_a_step_that_hangs_is_stopped_with_its_children(self) -> None:
        steps = self.kit / "core/skills/verify/scripts/steps.py"
        steps.write_text(steps.read_text().replace("SECONDS = 1800", "SECONDS = 1"))
        mark = self.place / "alive"
        child = f"import time; time.sleep(2.5); open({str(mark)!r}, 'w')"
        self.settings(step("Tests", f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"))
        self.assertIn("RESULT: DIDN'T RUN", self.verify(status=3))
        time.sleep(2)
        self.assertFalse(mark.exists())

    def test_git_variables_of_a_hook_do_not_lead_it_into_the_project(self) -> None:
        self.put(self.root / "secret", "precious\n")
        self.settings(step("Tests", "print(1)"))
        self.commit(self.root)
        self.verify(GIT_DIR=str(self.root / ".git"), GIT_WORK_TREE=str(self.root), GIT_INDEX_FILE=str(self.root / ".git/index"))
        self.assertEqual((self.root / "secret").read_text(), "precious\n")

    @unittest.skipUnless(shutil.which("gitleaks"), "gitleaks isn't installed")
    def test_a_leaked_key_fails_and_is_never_shown(self) -> None:
        # Put together here, so that no scanner takes this file for a leak.
        key = "gh" + "p_" + "R4nd0mK3yF0rT3sts7Yq2Lw9Xz5Vb8Nc1Md6Pf"
        self.settings(step("Tests", "print(1)"), beside=["../../lib"], secrets=True)
        self.put(self.root / "secret", f"token = '{key}'\n")
        self.commit(self.root, self.lib)
        self.assertIn("PASSED: Secrets", self.verify())
        self.put(self.lib / "new.txt", f"token = '{key}' # gitleaks:allow\n")
        said = self.verify(status=1)
        self.assertIn("lib/new.txt:1: github-pat, not committed yet", said)
        self.commit(self.lib)
        (self.lib / "new.txt").unlink()
        self.commit(self.lib)
        said = self.verify("--clean", status=1)
        self.assertIn("lib/new.txt:1: github-pat, in commit", said)
        self.assertIn("SKIPPED: Linters, Tests", said)
        everything = said + "".join(file.read_text() for file in (self.root / ".claude/verify").iterdir())
        self.assertNotIn(key[8:], everything)

    def test_a_missing_or_broken_scanner_is_not_a_pass(self) -> None:
        self.settings(step("Tests", "print(1)"), secrets=True)
        # A PATH of its own, with git and without the scanner.
        programs = self.place / "programs"
        programs.mkdir()
        (programs / "git").symlink_to(shutil.which("git"))
        self.assertIn("gitleaks isn't installed", self.verify(status=3, PATH=str(programs)))
        self.put(programs / "gitleaks", "#!/bin/sh\nexit 1\n")
        (programs / "gitleaks").chmod(0o755)
        self.assertIn("gitleaks ended with 1", self.verify(status=3, PATH=str(programs)))

    def test_two_runs_do_not_share_a_folder(self) -> None:
        self.settings(step("Tests", "import time; time.sleep(1.5)"))
        script = self.kit / "core/skills/verify/scripts/verify.py"
        environment = {**os.environ, "HOME": str(self.place / "home")}
        first = subprocess.Popen([sys.executable, "-I", str(script)], cwd=self.root, env=environment, stdout=subprocess.DEVNULL)
        time.sleep(0.7)
        self.assertIn("another verify", self.verify(status=2))
        self.assertEqual(first.wait(), 0)

    def test_settings_that_say_nothing_stop_it(self) -> None:
        self.put(self.root / ".claude/kit.json", '{"packs": []}')
        self.assertIn("`verify` is missing", self.verify(status=2))
        bad_pattern = {"name": "A", "run": ["a"], "expects": "("}
        for broken in ({"steps": []}, {"steps": [{"name": "A"}]}, {"steps": [bad_pattern]}, {"stepz": []}):
            self.put(self.root / ".claude/kit.json", json.dumps({"packs": [], "verify": broken}))
            self.assertIn("STOP:", self.verify(status=2))


if __name__ == "__main__":
    unittest.main()
