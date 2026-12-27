---
paths:
  - "**/*.swift"
---
# Swift Concurrency

Swift 6 language mode, strict checking, zero warnings.

## Isolation by package

- **Features and the design system**: `swiftSettings: [.defaultIsolation(MainActor.self)]` — UI code is main-actor by default.
- **Domain and KIT**: no default isolation. Clients and services run off the main actor.

## ViewModels and views

- ViewModels are main-actor `@Observable final class`es.
- Views start async work in `.task { await viewModel.onAppear() }` (cancelled with the view) — `.taskWhileTabActive(id:)` for a screen inside a tab (see `mvvm.md → View`) — or, for a button, `Task { await viewModel.onSaveTap() }`.
- **Work started by a value change uses `.task(id:)`**, never `Task {}` in `.onChange`: it is cancelled with the screen, and a newer value cancels the older work (picking a photo while one still loads).
- **A ViewModel never writes back a copy it read before an `await`**: by then the data may have changed. Ask the client for an atomic change (see `clients.md`).
- **An intent writes what the person chose**, never comparing it with the state on screen: a stream updates that state only after a write in flight comes back, so the comparison drops a quick second tap (`onAnalyticsToggle`).
- **Work that finishes after an `await` never overwrites what the person changed meanwhile**: record the person's choice and check it first (`hasPickedColor` before a suggested colour).
- **While a write is in flight, actions that change the same thing are disabled** (`canChangeWish` while a wish's photo is processed): an edit or a delete started then works on what is about to change.
- **Two streams from one `onAppear()`** run in `withDiscardingTaskGroup`; both stop with the `.task`.
- **A ViewModel doesn't create `Task {}`** unless the task must be cancellable later (debounced search); then it stores the handle and cancels it.
- **Observing data**: the client returns an `AsyncStream`; the ViewModel iterates it with `for await` inside the method `.task` calls.

## Clients

- Client closures are **`@Sendable`** and **not `@MainActor`** — work happens off main.
- Exception: an API that must run on main (`WKWebView`) hops to `MainActor` inside the live value; the closure signature stays the same.
- Long work checks for cancellation: `try Task.checkCancellation()` between steps (e.g. while parsing a page).

## Sendable

- **Models are `Sendable`.** Public types declare it explicitly.
- **An `actor` guards something that changes and is shared** (a cache, a store). A stateless type that needs one to compile has a different problem.
- **No `@unchecked Sendable`** unless you own the synchronization; prefer `Mutex` (Synchronization) to a hand-rolled lock.
- **Storage lives inside one actor** in the data client (the single writer of its files). Only `Sendable` domain structs cross the boundary; file I/O, encoding and image decoding never run on the main actor. The one exception: fonts register on main at launch, before the first frame.
- **In a main-actor package, pure values and arithmetic are `nonisolated`** (tokens, layout math like `MasonryPlan`); anything that touches assets or SwiftUI state stays main-actor.
- A closure stored in a `Sendable` value and called from the UI is **`@Sendable @MainActor`**, and the method that calls it is `@MainActor`.

## Don't

- No `DispatchQueue`, semaphores, completion handlers or `Task.detached` in new code.
- Never block a thread waiting for async work.
