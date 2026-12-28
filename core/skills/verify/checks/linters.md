# When Linters doesn't pass

1. **Name the rule** behind each finding: the linters' settings or the project's `.claude/rules/` say why it exists.
2. **Tell new from old**: `git blame` on the line. A finding in code this work didn't touch is still a failure, but say that it was there before.
3. **Propose the fix.** Most tools here have one of their own: `fix` in the pack's `pack.json`.

- Never silence a rule, in the code or in its settings, to make it pass. If the rule is wrong for this place, say so and let the author decide.
- Lines that start with `advice` don't fail the run. Look at them only when they are about files this work touched.
- `can't start` means the linter isn't installed: name it and where it comes from, and wait for a yes.
