---
name: verify
description: Prove that a project works - run its linters, build and tests in one go, with a strict pass or fail and no review of the code. Use when asked to verify or validate work, to check that it builds and the tests pass, before calling a change done, or before a review.
argument-hint: "[clean]"
allowed-tools: Bash, Read, Grep, Glob, AskUserQuestion
---

A script runs the checks and decides. You start it, read what failed and say why.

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
- **`FAILED`** (1) — open the step's log where it is named, find the cause in the code, and tell a broken change from a broken test or machine.
- **`DIDN'T RUN`** (3) — a step couldn't start, was stopped, or did nothing. Nothing is proven, so never call it passed.
- **`STOP`** (2) — something has to be put right first; the message says what. When `verify` is missing in `.claude/kit.json`, find how the project is built and tested in its documents, propose the steps, and write them after a yes. The top of `verify.py` describes them. A test step needs `expects`, so that a run with no tests can't pass. Ask whether the author also wants a `gate`: globs of the files that no agent may change and call done without a passed verify.

Lines that start with `advice` don't fail the run. Look at them only when they are about files this work touched.

## 3. Report, and change nothing

Two or three lines: the result, what was checked (committed code or the working folder), and for a failure its cause with the file and line.

- Don't fix, commit, push or install anything. Propose the fix and wait for a yes.
- Don't rerun a failure in the hope that it passes. If a second run is needed to tell a flaky test from a broken one, say that both happened.
- Never change a step, an `expects`, the `gate` or a linter's setting to make it pass.
- What the app looks like isn't checked here. If screens changed, say that somebody still has to look at them.

## Example

"Verify that the friends feature is ready": everything is committed, so it runs on copies, and says `FAILED: Build`, `error: no such module 'KitNavigation'`. The library beside the project has the module only as an uncommitted file. Report: "It fails for anyone but you: `KitNavigation` isn't committed in the library. Commit it there?"
