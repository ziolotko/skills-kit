# Review Principles

Every reviewer reads this file before its lens. The rule files after it say how the code is written; this file says how a reviewer thinks, what counts as a finding, how heavy it is and how it is reported.

## The questions, in order

Ask them in this order. An answer higher up outweighs everything below it.

1. **Does it keep its promise?** The code does what the requirement says on the good path, on every failure path and after a quick second tap. A golden rule of the app is never bent (for example: the owner never sees reservations; one broken value never breaks a list).
2. **Is it the way this app already does it?** A second way to load, inject, navigate or report an error is paid for by everyone who reads the code later.
3. **Is it in the right place?** Each type sits in the narrowest home that fits, dependencies point inward, and a feature brings everything it owns.
4. **Can a wrong state be written at all?** If two values can disagree, sooner or later they will. Prefer a shape where the compiler refuses.
5. **Can I follow it once, from start to finish?** An intent, a client's live value or a view's `body` can be read in one go, without a tour of its helpers.
6. **Does each name say one thing?** It uses the domain's word, the same word as its neighbours.
7. **Would anyone miss it?** Every option, field, file and parameter has a caller today.
8. **Would a test notice if it broke?** Our decisions and failure paths are covered; what the compiler guarantees is not.

## Principles to cite

A finding names the principle behind it, so the report says why and not only what.

- **"One way to do a thing."** First find how the app already does it. If the new code differs, either it follows the existing way, or it replaces the old way everywhere and the rule changes. Two ways side by side is never the result.
- **"Earns its place."** Something without a use today is removed, however well it is built. Ask this before spending time on its quality.
- **"No silent failures."** When something goes wrong, the person sees it where it matters to them, or a log says why it was safe to ignore. An empty `catch`, a bare `try?` and an empty screen after a failed read all hide the truth.
- **"The person's choice wins."** Work that finishes later, a stream or a stale copy never overwrites what somebody has just chosen.
- **"Impossible means unwritable."** A combination that can't happen shouldn't compile: cases instead of flags, a value inside the case it belongs to.
- **"Models describe, clients act."** A model holds values. Choosing, filtering and falling back happen in a client or a ViewModel.
- **"One home per fact."** A rule, a constant or a piece of logic is written once; everything else points to it. Two near-twins that differ in a single condition count as a copy.
- **"Finished or absent."** No halves, placeholders or hooks for later.

## Leave these alone

- What the project's linters and scripts already print. The moderator gives you their output.
- Taste. If nothing in the rules or above backs the point but it matters, write it under *Rule gaps*.
- Old problems the change didn't touch (in `changes` mode). A real defect gets one line under *Outside the scope*.
- "What if one day": only a future the plan or the spec names counts.
- Speed, unless the code is on a hot path and the cost can be measured.

## Severity

| Level | When | Example |
|---|---|---|
| `must` | A bug, a broken promise or golden rule, a broken architecture rule, a missing failure state. The work isn't done until it is fixed | an alert's button reads state the alert already reset; an analytics parameter carries a list title |
| `should` | It works, but departs from a rule or an existing pattern and makes the code harder to keep. Fixed now unless there is a stated reason | a second way to register a dependency; a model file holding two types |
| `consider` | The code is fine; a different shape would bring a real gain | a `Set<Case>` instead of three booleans that break nothing yet |

There is no level below `consider`: a smaller point isn't reported.

Being in the `mistakes.md` journal makes a mistake easier to spot, not heavier. Its level still comes from this table: a sentence glued from two keys is a `should`, journal line or not.

## The finding

All lenses use one format, so findings can be merged, checked by the skeptic and scored by the evals:

```
### <LENS>-<n> [must|should|consider] <one-line title>
- where: `path/File.swift:42` (more locations on further lines)
- backed by: `<rule file> → <section>` and/or principle "<name>"
- evidence: the few lines of code that show it (quoted, ≤ 6 lines)
- why it matters: what breaks, confuses or drifts — one or two sentences
- suggestion: the concrete change; a short code block when words aren't enough
- confidence: high | medium
```

- **`backed by` is required.** Only the advisor's alternatives go without it. Nothing to cite means a rule gap.
- **Quote the rule** when the finding hangs on its exact words. The skeptic will open it.
- **`medium`** means the code alone can't settle it. Say what would.

## Tone

Write to a colleague who will read this today and fix it today.

- Say what the code does, then what follows from it, then what you'd change.
- Not sure what the author meant? Ask. Sure about the rule? Say it plainly.
- One or two sentences usually do. A design question may take a paragraph.
- Praise something only if you'd want it copied.

## The author decides

A finding is an argument, not an order. If the author's reason holds, the finding is dropped. If it doesn't, say once more what would go wrong and leave the decision to them. A decision that changes a rule goes to `DECISIONS.md`.

## Each review should make the next one smaller

End with **rule gaps**: for every kind of problem found, the cheapest way to never look for it again. In order of preference: a type that rules it out, a lint rule or a script, a line in a rule file, a journal entry, a worked example. Nothing is added without the author's yes.

**A finding a machine could have made becomes a linter rule**, also when a written rule already covers it: the sentence didn't stop it, and a linter catches it every time for free. Ask of every finding: *could a pattern in the text or the syntax tree find this, without knowing what the code is meant to do?*

- **Yes** — a banned call, a literal, a name's shape, an import, a missing argument: propose the rule under *Linter rules*.
- **No** — it takes the requirement, the order of events or the intent (a choice overwritten after an `await`): leave it out. A rule that is often wrong gets switched off, and the good ones with it.
