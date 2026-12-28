---
name: verify
description: Prove that a project works - look for leaked keys and run its linters, build and tests in one go, with a strict pass or fail and no review of the code. Use when asked to verify or validate work, to check that it builds and the tests pass, before calling a change done, or before a review.
argument-hint: "[clean]"
allowed-tools: Bash, Read, Grep, Glob, AskUserQuestion
---

A script runs the checks and decides. You start it, read what failed, and either repair your own change or say why it fails.

Not for: whether the code is good. That is the review skill, and it comes after this one passes: there is no point in judging code that doesn't build.

## 1. Run it

From the project's root, in the background, because a build may take minutes. Add `--clean` when the author said `clean`, or when the question is whether the committed code works. Their words: `$ARGUMENTS`

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/verify/scripts/verify.py"
```

When everything is committed it checks fresh copies of the committed code, otherwise the working folder. The first lines say which.

## 2. Read the result

The last line is the result, and the exit status says the same:

- **`PASSED`** (0) — with `uncommitted changes` it proves only that this folder works, not what others would get. Always say that part too.
- **`FAILED`** (1) — open the step's log where it is named and find the cause.
- **`DIDN'T RUN`** (3) — a step couldn't start, was stopped, or did nothing. Nothing is proven, so never call it passed.

  After either of them the output names a guide, `what to do: …/checks/<kind>.md`. **Read it before you go on**; read no guide of a check that passed.
- **`STOP`** (2) — something has to be put right first; the message says what. When `verify` is missing in `.claude/kit.json`, find how the project is built and tested in its documents, propose the steps, and write them after a yes. The top of `verify.py` describes them. Give each step its `kind`. A test step needs `expects`, so that a run with no tests can't pass. Ask whether the author also wants a `gate`: globs of the files that no agent may change and call done without a passed verify.

## 3. When it didn't pass: whose failure is it?

- **Your own change broke it**, in a task you are working on: fix it and run this again, until it passes. Don't ask first; the author already asked for work that passes. Stay inside the task.
- **Anything else** — it was broken before, somebody else's change did it, the fix leads out of the task, or you were only asked to check: change nothing. Say what fails and why, propose the fix and wait for a yes.

Stop and report when the same failure is still there after two attempts, or when only a decision of the author's can settle it. A third guess costs more than a question.

Always, in both cases:

- Don't commit, push or install anything unasked.
- Don't rerun a failure in the hope that it passes.
- Never change a step, an `expects`, the `gate`, `.gitleaksignore` or a linter's setting to make it pass.

## 4. Report

Two or three lines: the result, what was checked (committed code or the working folder), what you repaired on the way, and for a failure that is left its cause with the file and line.

- What the app looks like isn't checked here. If screens changed, say that somebody still has to look at them.

## Examples

In the middle of a task, `FAILED: Unit tests`: the new field you added isn't in one expectation. It is your change, so you complete the test, run this again, and it passes. Report: "Passed on the second run; the first showed a test that didn't know the new field."

"Verify that the friends feature is ready": everything is committed, so it runs on copies, and says `FAILED: Build`, `error: no such module 'KitNavigation'`. The library beside the project has the module only as an uncommitted file. Report: "It fails for anyone but you: `KitNavigation` isn't committed in the library. Commit it there?"
