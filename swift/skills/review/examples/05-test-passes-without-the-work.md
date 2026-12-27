---
lenses: [tests]
---
# Example: A test that passes without the work it checks

## Context

The profile shows three stats read from the lists. When the lists can't be read, it shows no stats rather than zeros. `onAppear()` follows the settings and the lists as two tasks of one task group.

## Code

```swift
@Test
func unreadableListsShowNoStatsRatherThanZeros() async {
  let viewModel = withDependencies {
    $0.settingsClient = .previewValue
    $0.wishlistsClient.wishlists = { () throws(WishlistsError) in throw .unreadable }
  } operation: {
    ProfileViewModel()
  }

  await whileAppeared(viewModel.onAppear) {
    #expect(await waitUntil { viewModel.state == .loaded(.newInstall) })
  }
  #expect(viewModel.stats == nil)
}
```

## Finding

```
### TESTS-1 [should] "No stats" passes even if the lists are never read
- where: `Features/Tests/ProfileFeatureTests/ProfileFeatureTests.swift:126-129`
- backed by: `testing.md → ViewModels` ("Before asserting that something didn't happen, wait for a sign that the work ran"); `mistakes.md → Journal` ("`whileAppeared` runs the body before the work gets a turn")
- evidence: `#expect(await waitUntil { viewModel.state == .loaded(.newInstall) })`, then `#expect(viewModel.stats == nil)`
- why it matters: `state` comes from the settings, `stats` from the lists — another task. `stats` starts as `nil`, so the test stays green when the lists task never ran, and when a regression shows zeros after the assertion. The scenario its name promises isn't checked.
- suggestion: wait for a sign that the lists were read — their failure logged as a `warning` in a `LogRecorder` — then assert.
- confidence: high
```

## Why this matters

- **Severity** `should`: the app works; the test only looks like coverage.
- The question for every "nothing happened" assertion: would it fail if the code under test were deleted? A starting value that already equals the expected one means it wouldn't.
