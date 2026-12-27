---
lens: concurrency
rules: [concurrency.md, error-handling.md, logging.md, analytics.md, mistakes.md]
docs: []
applies-to: ["**/*.swift"]
skips: ["**/Tests/**", "**/DesignSystem/**", "**/Package.swift"]
---
# Lens: Concurrency, Errors, Logging and Privacy

What happens at runtime: on which actor, in what order, what happens when it fails, and what leaves the device.

## Look at

- **Isolation**: UI code main-actor, everything else off main; a UI callback stored in a `Sendable` value is `@Sendable @MainActor`.
- **Tasks**: a `Task {}` outside a view is stored and cancelled; no `Task.detached`, `DispatchQueue`, semaphores or completion handlers; streams iterated with `for await` inside the method `.task` calls; long work checks cancellation.
- **Races and ordering**: state read after an `await` that may have changed it; an alert or sheet binding read inside a task (journal in `mistakes.md`); destinations that start a `Task` per record instead of keeping order through one stream.
- **Sendable and actors**: public models declare `Sendable`; an `actor` only around shared state that changes; `@unchecked Sendable` only with owned synchronization (`Mutex`); file I/O, encoding and image decoding never on the main actor.
- **Errors**: typed throws only where a caller switches over cases; `do / catch` mapped to a display state, never `localizedDescription`; `CancellationError` is not a failure; retry is a user intent; no `fatalError`, `precondition`, `!`, `try!`; a broken invariant logs `fault` + `assertionFailure` + a graceful fallback.
- **Decoding**: every enum decoded from outside has `unsupported(…)`; collections decode lossily (`LossyList`); a skipped element is logged as `warning` with its id.
- **Logging**: the right level; logged where handled, not at every layer; values private by default, only non-personal ones public; tokens never logged; categories private to their module.
- **Analytics and privacy**: consent is three states and opt-in; nothing sent before `granted`; event parameters carry no personal data (names, titles, links, prices, free text).
- **The journal** in `mistakes.md`: does the code repeat a mistake recorded there about order, failure, stored data or deleting? Name the entry; the level still comes from `principles.md`.

## Walk

- **Reported failures**: `\blogger\s*\.(?:warning|error|fault)\b` — Does the person see this failure, and has the layer below already logged its cause? The two answers give the level and what the message must add (`logging.md → Rules`).

## Precedent to find

How the rest of the app handles the same kind of work: following a stream, saving, deleting with confirmation, mapping errors. A different error-to-state mapping or a different stream-following shape is "One way to do a thing".

## Not this lens

Where types live, naming and files (structure), view structure (swiftui).
