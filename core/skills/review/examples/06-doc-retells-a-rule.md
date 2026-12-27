---
lenses: [docs]
---
# Example: A document that retells a rule drifts from it

## Context

`PLAN.md` is the plan agents read before structural work (`CLAUDE.md` → Project map). Its section on error states summed up a rule in its own words. Meanwhile `mvvm.md` moved on: a failed save or delete is an alert, a value of the case it shows over, and every form shows one.

## Code

```markdown
- **Errors**: a failed load is the screen's `.loadFailed` state with «Try again». Modals only to confirm
  destructive actions, never to report a failure.
```

## Finding

```
### DOCS-1 [should] The plan forbids the alerts every form shows
- where: `PLAN.md:231`
- backed by: `docs.md` lens → "One home per fact" (a document outside `.claude/rules/` names the rule, never restates it); `mvvm.md → ViewModel` ("An alert is part of the case it shows over")
- evidence: "never to report a failure" vs `.saveFailed` / `.deleteFailed` in `mvvm.md` and in `WishFormView.swift`, `WishlistsView.swift`
- why it matters: an agent that reads the plan first builds a failed save as an inline banner or a `.loadFailed` state, and the next review flags it against `mvvm.md`. Two answers to one question, and the one in the plan is out of date.
- suggestion: replace the sentence with a pointer: "Errors: see `error-handling.md → Showing errors`."
- confidence: high
```

## Why this matters

- **Severity** `should`: it is a plan, not a rule file; a stale name or claim in a rule file or skill would be a `must`.
- The retelling was right when it was written. A copy stays right only as long as nobody changes the original, so the fix is to point to the rule, not to correct the copy.
