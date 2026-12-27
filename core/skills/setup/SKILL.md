---
name: setup
description: Connect a project to the skills kit - see what it is written in, choose its packs, write .claude/kit.json, copy the packs' rules and check that the linters are installed. Use in a project that has no .claude/kit.json yet, or to add a pack, refresh rules the kit has changed, or check an existing setup.
argument-hint: "[<pack>…]"
allowed-tools: Bash, Read, AskUserQuestion
---

The script does the work; you ask what it can't see. Packs the author names: `$ARGUMENTS`

1. **Look**, from the project's root. It changes nothing:

   ```bash
   python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/setup/scripts/setup.py" look
   ```

   - `FITS` — take the pack.
   - `ASK` — look for the answer in the code first (two or three searches). Ask the author only when the code doesn't settle it, and only when the packs it needs fit.
   - `STOP` — show the message and stop.

2. **Tell the author** in two or three lines which packs you'll use and why, and that this writes `.claude/kit.json` and copies the packs' rules to `.claude/rules/<pack>/`. Wait for a yes, unless they named the packs themselves.

3. **Apply**. Running it again is safe: it adds what is missing, refreshes copies of rules the kit has changed, and leaves what was edited here. Without packs it only refreshes.

   ```bash
   python3 -I "${CLAUDE_PLUGIN_ROOT}/core/skills/setup/scripts/setup.py" apply <pack>…
   ```

4. **Report what is left**, and do none of it unasked:
   - `NOT INSTALLED` — name the program and where it comes from. Install only after a yes; or the tool is switched off with `"tools": { "<name>": false }`.
   - `DOUBLE` — the project has its own copy of a rule the pack brings, so both load. Compare the two and say what differs; the author decides which stays.
   - `EDITED` — a copied rule was changed in this project. Show the difference and ask: a rule that is right for every project moves to the kit; otherwise delete the copy and apply again.
   - `IN THE WAY` — something else sits where the copies belong.

The rules load in the next session. From then on every session start brings the copies up to the kit, and git doesn't see them: a rule is changed in the kit.
