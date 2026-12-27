---
paths:
  - "**/*.swift"
---
# Logging

All logging goes through `KitLogging` (read its `README.md`). One `Logger` fans every entry out to its destinations: the console now; files and crash reporters later, as separate bricks, without changing call sites.

```swift
@ObservationIgnored
@Dependency(\.logger[.wishlistsFeature])
private var logger

logger.warning(
  "Unsupported currency \(code)",
  metadata: ["wishlistId": "\(list.id, privacy: .public)"]
)
```

## Levels

| Level | When |
|---|---|
| `debug` | Developer detail. Fine to be noisy |
| `info` / `notice` | Normal events worth seeing in a session (list created, sync finished) |
| `warning` | Unexpected but recovered: an `unsupported` value, a skipped element, a fallback used |
| `error` | An operation failed and the user saw a failure state |
| `fault` | A bug in our code (broken invariant). Always together with `assertionFailure` |

## Privacy

- **Every interpolated value is private by default** and shows as `<private>` outside a debug console.
- **Mark only non-personal values public**: ids, counts, durations, status codes, enum cases.
- **Never public**: names, titles of lists and wishes, links, emails, prices tied to a person, tokens. Tokens and passwords are never logged at all, not even privately.

## Categories

A feature declares its own category, internal, named after the module: `<Feature>/Logging/LogCategory+<Feature>.swift`.

```swift
extension LogCategory {
  static let wishlistsFeature: Self = "WishlistsFeature"
}
```

Every module does the same. A client declares its category privately at the bottom of its `LiveValue.swift`, named after the target (`.wishlistsClient`); a client over a brick does the same (`AnalyticsClient` logs as `.analyticsClient`). None is public, so no module sees another's categories and names never clash.

## Rules

- No `print`, `debugPrint`, `NSLog` or `os.Logger` in product code.
- Log where an error is handled, not at every layer it passes through. **Each layer logs only what it adds**: a brick its own cause (`FileStore`: the file and why), a client once where it turns that into its own error (the brick's error is lost after that), a ViewModel what the person then sees (`.loadFailed`, an alert) — never the same failure a third time with nothing new. A failure nothing on screen shows, whose cause a client already logged, is a `warning` naming the consequence (`Settings unreadable: analytics stay off`), or nothing.
- **Report what's wrong with stored data once.** A stream transform runs for every subscriber on every change: don't log inside it unless you remember what was already reported (`KitStorage`'s `ReportedProblems`, see `clients.md`). Each problem names the element by its id.
- Messages are lazy: don't pre-build strings or guard with `if` before logging; pass the interpolation directly.
- Tests use `Logger.noop` by default; to assert that something was logged, use `.recording(LogRecorder())`.
- A log destination never logs through `Logger` (it would loop) and sends only redacted text off the device.
- A destination keeps the order entries arrive in: slow work goes through one `AsyncStream` or serial queue, never a new `Task` per entry.
- Analytics are not logs: product events and consent rules are in `analytics.md`.
