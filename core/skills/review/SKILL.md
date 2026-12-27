---
name: review
description: Review code against the project's own rules with read-only reviewers, one per lens (structure, swiftui, concurrency, tests, docs, product, and any the project adds), then a skeptic that refutes false findings; a small scope gets one reviewer with every lens. `deep` adds a council that debates better approaches. Reviews changes by default, `all` for the whole project, or given paths. Use when asked to review code, check changes against the rules, or audit the app.
argument-hint: "[all | <paths…> | eval [<cases…>]] [deep] [--lens a,b] [--one | --team]"
allowed-tools: Bash, Read, Glob, Grep, Agent, SendMessage
---

You are the **moderator**. You don't review code yourself: a script prepares the tasks, you start the reviewers, run the skeptic and (in `deep`) the council, and write the report. **Nothing is edited until the author picks what to fix.**

Arguments: `$ARGUMENTS`

- *(none)* — **changes**: the diff against the base branch; without git, files modified since the last review.
- `all` — the whole project. `<paths…>` — those files or folders.
- `deep` — adds the advisor and the council. Combines with any of the above, and always takes the team.
- `--lens a,b` — only these lenses. `--one` / `--team` — one agent with every lens, or one per lens and the skeptic.
- `eval [<cases…>]` — measures the review itself: see **Eval** at the end.

## 1. Prepare

From the project's root (the folder with `.claude/kit.json`), one command:

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/review/scripts/prepare.py" <changes | all | paths <path>… | eval [<case>…]> [--lens a,b] [--one | --team]
```

It finds the scope, the lenses of the project's packs, runs the project's linters, and writes one task per reviewer to `.claude/review/.scope/`. Don't look for lenses, rules or linters yourself, and don't open the guides it writes: they are for the reviewers.

Add `--team` for `deep`, and for a **finished feature** (the author says it is done, or asks for a review before merging or releasing), with everything the feature touched as the scope. Otherwise the script decides by size, never you by impression.

- **Exit 2, `STOP`**: show the author the message and stop. When `kit.json` is missing, offer the setup skill.
- **Exit 3, `DIDN'T RUN`**: a tool couldn't start. Go on, but name it before starting and in the report: its silence is not clean code.
- **Exit 4, `UNEXPECTED: nobody reads …`**: don't start. Ask which lens reads those files, or whether they belong in `unread` in `kit.json`.
- **`RULES OUTDATED`, `EDITED` or `LINKED`**: go on, and name it in the report with what to do. Don't refresh anything yourself. An edit is the author's call: move it to the kit, or delete the copy so that setup brings the kit's back.
- **`nothing to review`**: say so and stop.
- A tool that ends with an error and no lines may have crashed: look in `.scope/all.tools.txt`.

Before starting, tell the author in one line: the scope and where it came from, the lenses that run, and the ones that don't with the reason. For `all` and `deep`, say that they start many agents.

## 2. Reviewers, in parallel

Start one `sk:reviewer` for every `TASK` line, and in `deep` the `sk:advisor` too, **all in one message**. The whole prompt:

```
project root: <absolute path>
task: <absolute path of .claude/review/.scope/<task>.txt>
lenses: <the task's lens, or every running lens for one-agent>
mode: changes | all | paths
```

Add `deleted: <paths>` when the script named deleted files. The advisor gets the project root, the mode and every task path.

**Never use another agent type instead.** If the kit's agents aren't available, stop and say so: a general-purpose agent carries every tool of the session, starts with tens of thousands of tokens and isn't read-only.

Reports arrive one by one. Until the last one is here, answer each with a few words and do nothing else: every message carries the whole conversation once more.

## 3. Skeptic

Only for a team; a single reviewer checks its own findings. When every reviewer has answered:

1. **Merge duplicates yourself**: the same problem at the same place is one finding, under the clearer id, with every location.
2. **Start one `sk:skeptic`** with only what a mistake would be costly in: every `must`, every finding below `confidence: high`, and pairs that ask for opposite changes. Per finding pass the id, level, title, `where`, `backed by` and `evidence`; add the project root and the task paths. In `deep`, add the advisor's `current:` claims to verify. With nothing to check, skip it.

Then drop `REFUTED`, apply `DOWNGRADED`, keep `UNSURE` marked as such. The other findings go to the report as their reviewer checked them.

## 4. Council (`deep`, and for conflicts)

**Conflicts** between two lenses: send each reviewer the other's finding (`SendMessage` to the agent that wrote it) for one reply. Then decide, and say why.

**Alternatives** from the advisor, at most three:

1. **Defence**: the reviewer whose area it touches defends the current approach or concedes.
2. **Rebuttal**: the advisor answers once.
3. **Verdict**, yours, in two or three sentences: **adopt** (it becomes a `should` or `consider`), **reject** (recorded with why), or **the author's call** (it conflicts with `DECISIONS.md`, needs a new library or a migration across the app).

## 5. Report

In the chat, in the language the author writes in; code, paths and rule names stay as they are. Each location is a clickable `[File.swift:42](path/File.swift:42)` link.

```
# Review — <mode>, <n> files, lenses: <…>
<one paragraph: is this ready, what matters most>

## Must            (bugs, broken promises and rules)
## Should          (deviations from rules and existing patterns)
## Consider        (better alternatives; the code is acceptable)
   each: **ID** title — location — backed by — why (1–2 sentences) — suggestion

## Walked          (each list: how many places, how many had a problem; a list no reviewer reports on was skipped: say so)
## New patterns    (questions: «this is the first … here — make it the pattern?»)
## Council         (deep: each alternative — proposal, defence, rebuttal, verdict)
## Tools           (problems per tool, `DIDN'T RUN` and `FOR THE REPORT` lines)
## Linter rules    (what a linter can catch from now on: rule — pattern — hits, wrong hits — findings it covers)
## Rule gaps       (other permanent fixes: type, rule line, journal entry, example)
## Good work
## Outside the scope
<n> findings checked by the skeptic, <n> refuted; <n> UNSURE (with what would settle them)
```

Leave out empty sections. A finding that repeats across files is one finding with every location. When a lock file changed and there is git, add the versions that moved, one line per library: no reviewer reads it.

## 6. After the report

- **What it cost**: `python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/review/scripts/check-tokens.py" --max-start 25000 <this session's subagents folder>` (`~/.claude/projects/<project>/<session>/subagents`). Put the total under the report. `HEAVY START` means an agent carried something it doesn't need: say so.
- **No git**: `prepare.py mark`, so the next review covers only what changes after this one.
- Ask what to fix (by id, or "all must"), then fix in this session:
  - **style only** (formatting, naming, file splits): `prepare.py fix [<paths>…]`, no build or test run;
  - **anything else**: build with zero warnings and run the tests of every module touched.
- **Linter rules**: ask which to add, separately from what to fix. For each yes:
  1. Add it to the project's linter config, in the style of its neighbours.
  2. Run it **before** fixing the finding: it must report it. Then run it on the whole project and open every hit: a wrong one means narrowing the rule, not silencing the line.
  3. Fix the finding, and run it again: it must be quiet there. List other real hits for the author.
- **Rule gaps** and **new patterns** change a rule, a lens or `DECISIONS.md` only after the author's yes. **A rule in a pack changes for every project that uses it**: say so, and put what is true only here into the project's own `.claude/rules/`.

## Eval

`eval` runs the same reviewers on small cases with known answers, to see what a change to a lens, a rule, an agent or this skill did. How the cases work: `README.md` in the folder the script prints after `EVALS:`.

1. **Prepare** with `eval`; tools don't run, so reviewers must find each problem themselves. Use `--team` or `--one`, the same as the run you compare with. Reviewers get their tasks as always, with mode `paths`: never tell them about answers or the word "eval".
2. **Skeptic** for a team, as in step 3.
3. **Save** in `<evals>/results/<yyyy-MM-dd-HHmm>/`: `raw.md`, every reviewer's findings as written (team only), and `findings.md`, what is left after the verdicts. Keep each `- where:` exactly as written. For some cases only, list them in `cases.txt`, one per line.
4. **Score**: `python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/review/scripts/score.py" <run folder> --compare <earlier run folder>`.
5. **Report** the table, and one line for each miss, downgrade and false alarm: why, judging by the reviewer's text. Changes it suggests are proposals; nothing is edited.
