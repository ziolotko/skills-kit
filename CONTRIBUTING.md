# Changing the kit

**What only one skill uses is in its folder; what any skill can use is beside `skills/`.** A pack uses the same path for what it adds to a skill. A folder with a `SKILL.md` is a skill you can run; one without it is read by the skill of that name.

- **A new stack**: a folder with `pack.json`, `rules/` and `skills/review/lenses/`. No script changes. The fields of `pack.json` are described at the top of [`core/scripts/kit.py`](core/scripts/kit.py).
- **A new skill**: `/sk:create`. It lands in `core/skills/`, in `<pack>/skills/` when only that stack needs it, or in the project. A skill never reaches into another skill's folder; a script two skills need moves to `core/scripts/`.
- **A lens** named like a pack's adds to it, or replaces it with `replaces: [true]`.
- **The review keeps reading past the same kind of problem**: a line in the lens's `## Walk`. A script finds every such place, and the reviewer answers a question at each.
- **A rule is changed here**, never in a project's `.claude/rules/<pack>/`. Those are copies, refreshed when a session starts ([`core/hooks.json`](core/hooks.json)): Claude Code doesn't load rules with `paths` through a link out of the project.
- **After a script changes**: `/sk:verify`. It looks for leaked keys and runs every test:

  ```bash
  for test in core/skills/*/scripts/test_*.py; do python3 -I "$test"; done
  ```

- **After a rule, lens or agent changes**: `/sk:review eval` shows whether reviews got better.

To work on the kit and use it at the same time, add your local copy: `/plugin marketplace add <path to this folder>`. Claude Code reads it from there, so a change reaches every project in its next session.
