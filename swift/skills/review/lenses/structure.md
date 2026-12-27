---
lens: structure
rules: [code-style.md, type-driven-design.md, mistakes.md]
docs: [CLAUDE.md, ARCHITECTURE.md, DECISIONS.md, PLAN.md]
applies-to: ["**/*.swift", "**/*.plist", "**/*.entitlements"]
skips: ["**/Tests/**"]
every-shard: ["**/Package.swift"]
---
# Lens: Structure

How types and names are shaped, and where code lives. The question behind every finding: *will this still be easy to change in a year?*

The tool output already has what the formatter and the scripts found: never repeat it. Judge what it means and what the scripts let through (a data table without its stated reason).

## Look at: types and names

- **Files**: one type per file, named after it; one view per file (`<Idea>View.swift`) with its `Props` in `<Idea>Model.swift`; no grab-bag files; entity types share the entity's prefix (`WishDraft`, not `DraftWish`).
- **Constants in one nested `Constants`** (or `Limits`), not loose `static let`s, whatever their access level; look for unnamed literals in the middle of a type too.
- **`@Init`** for every memberwise init; a hand-written `init` only for the exceptions `code-style.md` lists — check which exception applies.
- **Types over flags**: two or more states → an enum; parallel booleans of one category → `Set<Case>`; ids are `Tagged`; meaningful primitives get a type (`Money`, not `Double` + `String`); input is parsed into a type once, at the boundary, and trusted after.
- **One concept, one name**: a concept is spelled the same in every module, folder, file, type, test, route, accessor, log category, analytics name, catalog key and doc (`code-style.md` → "One concept, one name"). Search for the old or a sibling spelling (`List…` next to `Wishlist…`), whole words and prefixes; a mismatch is a `should`, a name clashing with a system type (`List`) a `must`.
- **Naming**: domain concepts, not roles (`…Manager`, `…Helper`, `…Handler`); `Id` not `ID`; intents in the present tense (`onSaveTap()`); a member with no arguments is a `var`; a name means one thing where it stands.
- **The hand-written rules**: two or more arguments, parameters, cases or ternary branches one per line; an attribute with arguments on its own line; `.empty`, `.zero`, `.space`, `.newline` instead of literals.
- **Comments**: English only; none that restate the code; `///` only where the contract isn't obvious; every `try?` has its reason; no `TODO`, `FIXME`, stubs; a temporary piece says so in a `- Important: **Temporary.**` paragraph.
- **Stand-in values**: a stored property given a value at its declaration or in `init` that the code later replaces with the real one, read from a client, the locale or settings (`WishDraft(currency: .hryvnia)` before `onAppear` picks the currency). It is a hidden "not read yet" state (`type-driven-design.md` §7): ask what the value means before the real one arrives; if the answer is "nothing", it is a finding.
- **Nothing unnecessary**: dead state (written, never read), unused parameters, speculative options, magic values.
- **The journal** in `mistakes.md`: does the code repeat a mistake class recorded there? It has already cost a bug once, so name the entry; the level still comes from `principles.md`.
- **Third-party libraries**: anything not in the app's approved list (its `CLAUDE.md`) is a `must`.

## Precedent to find

For a new type or helper: does the codebase already have one that does this (search by what it does, not by its name)? A near-duplicate is "One home per fact" or "One way to do a thing".

## Not this lens

View structure and resources (swiftui), isolation and errors (concurrency), the tests' own code (tests).
