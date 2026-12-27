---
lenses: [concurrency]
---
# Example: An intent compared with the state on screen loses a quick tap

## Context

Profile has an analytics switch. `state` follows the saved settings through a stream; the intent writes the new consent through `settingsClient.update`.

## Code

```swift
func onAnalyticsToggle(_ isEnabled: Bool) async {
  let consent: AnalyticsConsent = isEnabled
    ? .granted
    : .denied
  guard case let .loaded(settings) = state, settings.analyticsConsent != consent else { return }
  do {
    try await settingsClient.update { $0.analyticsConsent = consent }
  } catch {
    logger.error("Cannot save analytics consent: \(String(describing: error), privacy: .public)")
    saveFailed = true
  }
}
```

## Finding

```
### CONCURRENCY-1 [must] A quick on → off leaves analytics on
- where: `Features/Sources/ProfileFeature/ProfileViewModel.swift:112-124`
- backed by: `concurrency.md → ViewModels and views` ("An intent writes what the person chose, never comparing it with the state on screen")
- evidence: `settings.analyticsConsent != consent else { return }` — `state` is what the stream last delivered
- why it matters: the stream updates `state` only after the first write comes back. Switch on, then off before it does: the second tap compares `.denied` with the old `.denied` on screen and returns. The file says `.granted`, the switch shows off, and analytics keeps sending.
- suggestion: drop the guard and write `consent` as given; writing the same value twice is harmless.
- confidence: high
```

## Why this matters

- **Severity** `must`: the person withdrew consent and the app didn't hear it — a privacy promise, not a glitch.
- The question for every guard in an intent: is the value it compares with the person's choice, or a copy that a stream may not have caught up with yet?
