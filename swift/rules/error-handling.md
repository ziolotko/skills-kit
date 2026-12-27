---
paths:
  - "**/*.swift"
---
# Error Handling

## The golden rule: one broken value never breaks a list

Data from outside (server, files, parsed pages) can contain values we don't know yet. **Decoding a collection must never fail because one element or one enum value is unknown.** Decode the unknown value into an explicit case, log it as a `warning`, and keep going:

```swift
public enum Currency: Sendable, Equatable {
  case uah
  case usd
  case eur
  case unsupported(String)
}

extension Currency: Decodable {
  public init(from decoder: Decoder) throws {
    let code = try decoder.singleValueContainer().decode(String.self)
    switch code {
    case "UAH":
      self = .uah
    case "USD":
      self = .usd
    case "EUR":
      self = .eur
    default:
      self = .unsupported(code)
    }
  }
}
```

- Every enum decoded from outside has an `unsupported(…)` case — and **a value the app can't use is kept, not dropped**: writing the element back keeps it as it was in the file (`WishPhoto.unsupported(kind:)` leaves the stored photo untouched). A change writes back only the fields it changed, so a value this version can't read survives an edit of another field (`StoredSettings.update`).
- An element that can't be decoded at all is skipped by a lossy collection decode (`LossyList` from `KitCodable`) and logged as a `warning` with its id (`privacy: .public`); the rest of the list loads.
- The UI shows `unsupported` values gracefully (e.g. the raw currency code) instead of hiding the whole item.

## Boundaries

Validate and throw where data enters: server responses, user input, files, parsed web pages. Inside the domain, trust typed values; no defensive checks on non-optional values.

## Typed errors

- **Each client has its own error enum**: `enum WishlistsError: Error, Equatable { … }`. It never carries a brick's error type (see `clients.md`).
- **Typed throws** (`throws(WishlistsError)`) only where the ViewModel really switches over the cases. Elsewhere plain `throws` with the enum is enough.

## In the ViewModel

- **Catch with `do / catch`**: a failed load sets `state = .loadFailed` (no payload: the view shows the screen's own text and «Try again»), logged at `error`.
- **Never show `localizedDescription`** — users see our own localized text.
- **`CancellationError` is not a failure.** A cancelled `.task` shows nothing and logs nothing.
- **Retry is a user intent**: `onRetryTap()` starts the load again. No retry loops in ViewModels. Automatic retry of network requests lives only inside the networking brick.

## Showing errors

- **Inline first**: a field message, a banner, an inline retry. Errors are handled in the feature where they happen, not passed up.
- **A full-screen error** only when the screen could not load at all.
- **Alerts are for actions the person started**: confirming a destructive one (delete a list, delete the account) and saying that one failed (`.saveFailed`, `.deleteFailed` — see `mvvm.md`). A failed load is never an alert: it is the screen's `.loadFailed` state.
- **Every screen or sheet that loads data declares a `.loadFailed` state** with a retry, whether the data comes from the network or from local storage. A failed load never lands in an empty or "not found" state: those mean the data was read and really is empty or missing. Retry bumps a `loadAttempt` the view keys its task on (`.task(id: viewModel.loadAttempt)`).

## `try?`, `try!`, crashes

- **A `try?` says why losing the error is fine**, in a comment — on the lines above its statement or at the end of its line (`/sk:review` checks it with `args-lint`).
- **No `try!`, `!`, `as!`.**
- **Broken invariant** (a bug in our code): log `fault`, call `assertionFailure`, return the most graceful fallback (`.empty`, `.zero`, first valid element, `.loadFailed`). Debug stops loudly; release degrades instead of crashing.
- **Never `fatalError` / `precondition` / `preconditionFailure`** in product code. The one exception is an `@unknown default` over an SDK's enum.

## Logging errors

Log at the point of handling, with the right level (see `logging.md`): `warning` for recovered surprises, `error` for failed operations, `fault` for bugs. Personal data stays private.
