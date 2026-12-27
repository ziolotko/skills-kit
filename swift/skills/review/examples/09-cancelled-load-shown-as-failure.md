---
lenses: [concurrency]
---
# Example: A cancelled load shown as a failure

## Context

The wish form reads the lists once to fill its picker. `onAppear()` runs in `.task`, so it is cancelled when the sheet goes away; `firstElement` (`KitAsync`) returns `nil` only then, when the stream ends without a first value.

## Code

```swift
func onAppear() async {
  guard state == .loading else { return }
  do {
    guard let loaded = try await wishlistsClient.wishlists().firstElement else {
      state = .loadFailed
      return
    }
    state = .editing(
      WishFormDraft(…),
      wishlists: loaded
    )
  } catch {
    logger.error("Cannot load lists for the wish form: \(String(describing: error), privacy: .public)")
    state = .loadFailed
  }
}
```

## Finding

```
### CONCURRENCY-1 [must] A sheet closed while loading opens next time with an error
- where: `Features/Sources/WishFeature/WishFormViewModel.swift:80-93`
- backed by: `error-handling.md → In the ViewModel` ("`CancellationError` is not a failure"); `mistakes.md → Journal` ("A stream that ends without a first value was cancelled, not failed")
- evidence: `firstElement else { state = .loadFailed }`, and `guard state == .loading` at the top
- why it matters: `nil` means the task was cancelled, not that the read failed. The form shows «Couldn't load» for a moment, and if the view model survives, the guard keeps the error on the next appearance instead of loading again.
- suggestion: return without touching `state`; the next appearance loads again.
- confidence: high
```

## Why this matters

- **Severity** `must`: it is a bug the person sees, and it breaks an explicit rule. The screen reports a failure that didn't happen, and the error stays until «Try again». That nothing is lost doesn't make it a `should`.
- `nil`, an empty array and `.none` usually mean something specific. Before mapping one to a failure, check what the API says it means.
