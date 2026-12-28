---
name: implement
description: Take one task from the request to finished work - agree on a plan, write the code and its tests, verify until it passes, then review it once and repair what the author chooses. Use when asked to implement, build or finish a feature, a fix or a task from the roadmap or the specs.
argument-hint: "<the task, or where it is written>"
allowed-tools: Bash, Read, Glob, Grep, Edit, Write, Skill, AskUserQuestion
---

One task goes round until it is done. The author decides twice: on the plan, and on what the review found. Between those, don't stop to ask what the code, the rules or the specs can answer.

Not for: a question, an idea that isn't settled yet, or a change of one obvious place. Do that directly; when it changes code, end with the verify skill.

The task: `$ARGUMENTS`. When it is empty, ask which one.

## 1. Context

Read before planning:

- the task where it is written: the roadmap, a spec, an issue;
- the project's `CLAUDE.md`, and the decisions and specs about this subject;
- the code it touches, and one place that already does something similar.

Look at `git status` too. Changes that are already there belong to somebody else: remember which, and leave them alone.

## 2. Plan, and wait for a yes

**When `CLAUDE.md` names the project's own skill for proposing a change, run that one**, and its proposal is the plan. Show the author what it says in a few lines, with what "done" means and what is left to decide. Otherwise write in the chat:

- **What changes**, for the person who uses it, in one or two sentences.
- **Done means**: a short list. Each line can be checked, and says how: a test, or somebody looking at a screen.
- **Where**: the parts of the code, and what stays untouched although it is close.
- **To decide**: only what the author has to choose, each with your recommendation.

Stop here until the author agrees. A plan that already has their yes isn't asked about again.

**That yes starts step 3 as well.** A proposing skill may say that the author has to start the next one: here they did, by starting this skill and agreeing to the plan.

## 3. Write it

- When the project has a skill of its own for carrying out an agreed proposal, run it with that proposal, and let it keep its own list of tasks. Its "complete" means that the code is written: go on with step 4 here. If it pauses on a failure that is yours to repair, repair it and continue.
- **The project's rules bind the code**, and they load when a matching file is opened. So before you create a file, read one like it nearby.
- Tests are written with the code: every line of "done means" that a test can check gets one.
- Go in steps that build. Stay inside the plan; note anything else worth doing for the report.
- When the plan turns out to be wrong, stop, say what you found and propose the change. Don't quietly build something else.

## 4. Verify until it passes

Run the verify skill and follow it. It says which failures are yours to repair without asking, and when to stop. Go on only after `PASSED`.

When the project has no `verify` in `.claude/kit.json`, that skill proposes the steps. Until the author agrees to them, run the project's own build and tests, and say that this is what you did.

## 5. Review once

Run the review skill on the files of this task, by their paths when the folder has changes of others too. It comes after a passed verify: judging code that doesn't work yet is wasted.

It ends with findings and asks the author what to fix. **Wait for the answer**; add which ones you would fix, and why.

Then repair the chosen ones and go back to step 4. Don't review a second time unless the author asks, or the repairs changed how it is built.

## 6. Report

- Every line of "done means", and what proves it: the test, or `not checked` with who has to look.
- The last verify: its result, and whether it saw committed code or the working folder.
- Findings the author left, and what you noticed on the way.

If the project has a skill for closing a proposal, such as folding it into the specs, offer it; run it only after a yes. Don't commit or push unasked.

## Example

"Implement: an event's date can't be in the past." The project proposes changes in a spec tool, so you write the proposal: the picker starts at today, an old date stays readable, two lines of "done" with a test each and one to look at. The author agrees. You write the code and the tests; verify fails on a test of yours that depends on today's date; you give it a fixed clock, and it passes. The review finds two things; the author picks one, you repair it, verify passes. Report: "Done. Both tests are there; the picker itself still needs a look on a phone. Commit it?"
