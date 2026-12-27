---
lens: product
rules: []
docs: [CLAUDE.md, PRODUCT.md, DECISIONS.md, ROADMAP.md]
needs: [openspec]
applies-to: ["openspec/**"]
searches: ["**"]
shard: never
---
# Lens: Product

Does the app do what its requirements promise — no less, no more? Judge behaviour, not how the code is written.

## Where the requirements live

- `openspec/specs/<capability>/spec.md` — how the app behaves now: each `### Requirement:` with its `#### Scenario:` WHEN / THEN.
- `openspec/changes/<change>/` — a change in progress. Its spec delta wins over the current spec for that capability.
- `openspec/changes/archive/` — finished changes. They say **why** the behaviour is what it is and which cases somebody already thought through: a decision in an old `design.md` that the code no longer keeps is a finding. Where the archive and a current spec disagree, the current spec wins.

Read the requirements first, then go from each one to the code: search for the screen, the client or the event it names and follow the path.

## Look at

- **Every requirement and scenario is kept**, the failure, empty and quick-second-tap cases too. Broken or missing behaviour is a `must`.
- **Requirements that contradict each other**, or leave out a case the person will meet (nothing yet, no access, cancelled halfway, deleted elsewhere). Quote both sides.
- **Nothing beyond the requirements**: behaviour no spec describes is a `should` — the spec is updated or the behaviour goes.
- **The app's golden rules** in `CLAUDE.md` hold on every path, not only on the obvious screen.
- **What the person is told is true**: a failure never looks like "nothing here", a finished action really is saved, a destructive one asks first.
- **Fixed decisions**: code that quietly reopens one is the author's call. Report it, don't judge it.
- **`tasks.md` is honest**: ticked means done, done means ticked.

A finding names the requirement in `backed by` (`openspec/specs/wishes/spec.md → <requirement>`) and the code in `where`.

## Walk

- **Scenarios**: `^#### Scenario: .+$` in `openspec/specs/**/*.md` — Does the scope do, or cause, what this scenario describes? If not, go on. If it does, follow every way the person can get there, not only the first: the same action from another screen, a menu or a sheet must end the same way.

## Precedent to find

How the app already behaves in the same situation: an empty list, a failed save, a deletion. A feature that behaves differently is a product inconsistency even when each behaviour is fine on its own.

## Not this lens

How the code is structured or styled, whether the documents are well written (docs), missing tests (tests).
