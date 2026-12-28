# When Secrets doesn't pass

**Never print, quote or repeat the key**, not even a part of it, and don't open it to look. The file, the line and the kind of key are enough for the report.

1. **Is it a real key?** Judge by its place and name: a sample in a test or a public identifier isn't one. When unsure, treat it as real.
2. **Where did it get to?**
   - `not committed yet` — it has to leave the code: into a local file git ignores, or the keychain. If you put it there in this task, do it yourself.
   - `in commit …` — see whether the commit was pushed: `git branch -r --contains <commit>`.
3. **Say what follows:**
   - **Pushed**: the key is stolen. The author has to replace it at the service it belongs to, first of all. Deleting the line, or the repository, doesn't help.
   - **Only local**: the key is still in the history, so deleting the line isn't enough. Rewriting history is the author's decision; never do it unasked.
   - **Not a secret**: propose its line for `.gitleaksignore`, with a comment why. Add it only after a yes.

`gitleaks isn't installed` — say where it comes from (`brew install gitleaks`) and wait. Don't switch the step off.
