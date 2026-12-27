---
name: create
description: Create a new skill for the skills kit or for one project - check that it is needed at all, choose its form, name and place, write it short, and try it on real requests. Use when asked to create, add or write a skill, to turn work just done into a skill, or to decide whether something should be a skill, a rule or a script.
argument-hint: "[<name>] [what it should do]"
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, Agent, AskUserQuestion
---

A skill has to earn its place: its description is in every session, and somebody has to keep it true. Most ideas end at step 1, and that is a good result.

Not for: a new pack (the kit's `CONTRIBUTING.md` says how), or a change to an existing skill (edit it, then do steps 5 and 6).

The author's idea: `$ARGUMENTS`

## 1. Is it needed?

Ask for **two real times this was already done by hand**, and what was annoying about them. The conversation or the git history may show them: look there first. Work planned for later doesn't count. With fewer than two, say so and stop; offer to come back when it has happened again.

The author may overrule this. Then write down in one line what they expect to gain, and check exactly that in step 6.

## 2. Is a skill the right form?

Take the first that fits:

| What it is | What it becomes |
|---|---|
| Something a pattern can find, a banned call or a name's shape | a linter rule |
| Always the same steps, no judgement | a script |
| Something Claude must know whenever it touches that code | a line in a rule file |
| A variant of a skill that exists | an argument of that skill |
| Steps with judgement in them, started on request | **a skill** |

For anything but the last row, say what you suggest and where it goes, and stop. Do it only after a yes.

## 3. Name and place

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/create/scripts/create.py" list
```

- **Does one of these already do it**, or half of it? Compare what they do, not only their names; look at the other skills of this session too. If so, propose changing that one.
- **Name**: a verb, with an object when the verb alone isn't clear (`verify`, `new-client`). Two skills that sound alike compete, and Claude starts the wrong one.
- **Place**, the narrowest that fits: `project` when only this project needs it; a pack when only that stack or architecture does; `core` when it is true for any stack. What differs between projects is read from the project's files, never written into a skill of the kit. A pack's skill is visible in every project, so its description names the stack.
- **Who starts it**: a skill that others can see the result of (commit, push, publish) gets `disable-model-invocation: true`, so only the author starts it.

Tell the author the name, the place, the steps in one line each, and what it will never do. **Wait for a yes.**

## 4. Write it

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/create/scripts/create.py" new <name> --in <core | pack | project>
```

Fill in the `SKILL.md` it makes, in English:

- **Description**: what it does in one clause, then `Use when` with the words a person would really say. How it works belongs in the text.
- **Every line tells Claude what to do.** No history, no praise, nothing Claude would do anyway. Give the reason where the rule isn't obvious: a reason covers cases the rule forgot.
- **One instruction per question.** Two that pull apart are worse than none. One worked example beats three paragraphs.
- **It checks first and stops with a clear reason**, instead of repairing what it wasn't asked about.
- **It asks before anything that others see or that can't be undone**: a push, a message, a deletion. It never prints a secret.
- **Mechanical steps go into a script** in its `scripts/`, with a `test_<script>.py` beside it. A script gives the same answer every time and costs almost nothing.
- **Shared things**: a skill never reaches into another skill's folder. A script a second skill needs moves to `core/scripts/`; a rule is named, not repeated.
- Details needed only sometimes go into `references/`, and the text says when to open them.

## 5. Check it

```bash
python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/create/scripts/create.py" check <name>
```

Put right every `PROBLEM`, and run the skill's own tests. Then read the text once as somebody who knows nothing of this conversation: is there a step that can be understood in two ways, or one that nobody would miss?

## 6. Does it help?

Take two or three real requests: the ones from step 1. Tell the author that this starts two agents for each, and wait for a yes.

For each request start two `general-purpose` agents in one message: one gets the request and the path of the `SKILL.md` to follow, the other only the request. **Each works on its own copy of the project in a temporary folder**, with nothing pushed or sent. Skip a request that can't be tried safely, and say so.

Compare the results, not the texts: what did the skill get right that plain Claude didn't, and what did it cost? Then propose one:

- **keep** — it was better, and in what;
- **change** — what went wrong, back to step 4;
- **drop** — no better than without it. Delete it only after a yes.

## 7. Report

In a few lines: where it is, how to start it, what step 6 showed or that it wasn't tried. A new skill appears in the next session, or after `/reload-plugins`. Don't commit.

## Example

"Make a skill that sorts imports": step 2 stops it. There is no judgement in sorting, so the answer is a formatter rule, and where to add it.

"Make a skill that checks my work before I call it done": done by hand after each of the last three features, and no skill does it. It needs judgement (which modules were touched, is a failure real), so it is a skill: `verify`, in `core`, reading the build and test commands from the project.
