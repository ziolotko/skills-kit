---
paths:
  - "**/Tests/**"
  - "**/*Tests.swift"
---
# Testing

Swift Testing (`import Testing`, `@Test`, `#expect`, `#require`). One test target per module.

## ViewModels

Create the ViewModel inside `withDependencies`; it captures the dependencies at init:

```swift
import Dependencies
import Testing
@testable import WishlistsFeature

@MainActor
struct WishlistsViewModelTests {
  @Test
  func showsEmptyStateWhenThereAreNoWishlists() async {
    let viewModel = withDependencies {
      $0.wishlistsClient.wishlists = { AsyncStream { $0.yield(.empty); $0.finish() } }
    } operation: {
      WishlistsViewModel()
    }

    await viewModel.onAppear()

    #expect(viewModel.state == .loaded(.empty))
  }

  @Test
  func createWishlistOpensTheNewWishlistSheet() {
    let router = NavigationRecorder()
    let viewModel = withDependencies {
      $0.navigationClient = .recording(router)
    } operation: {
      WishlistsViewModel()
    }

    viewModel.onCreateWishlistTap()

    #expect(router.calls == [.present(.newWishlist)])
  }

  @Test
  func aFailedDeleteSaysSoAndStays() async {
    let router = NavigationRecorder()
    let viewModel = withDependencies {
      // The real client on preview data, with only the call under test failing.
      $0.wishlistsClient = .preview(PreviewData.wishlists)
      $0.wishlistsClient.deleteWishlist = { _ throws(WishlistsError) in throw .unwritable }
      $0.settingsClient = .previewValue
      $0.navigationClient = .recording(router)
    } operation: {
      WishlistsViewModel()
    }

    await whileAppeared(viewModel.onAppear) {
      // An alert shows over the lists only: read them first.
      #expect(await waitUntil { viewModel.state != .loading })

      await viewModel.onDeleteConfirm(PreviewData.birthday)

      #expect(viewModel.alert == .deleteFailed)
      #expect(router.calls.isEmpty)
    }
  }
}
```

- Stub **only what the test uses**; everything else stays `unimplemented` and fails loudly if touched.
- `logger` defaults to `.noop`; to assert a warning, use `Logger(subsystem: "test", destinations: [.recording(recorder)])`.
- Clocks: inject `\.continuousClock` and use `ImmediateClock()` / `TestClock()`; never sleep in tests.
- A ViewModel that follows a stream (its `onAppear()` never returns): run it with `whileAppeared(viewModel.onAppear) { … }` and wait for the state with `#expect(await waitUntil { … })` — both from `KitTestSupport`, which only test targets link.
- **Before asserting that something didn't happen, wait for a sign that the work ran** (the stream was read, a flag turned): `whileAppeared` runs its body before the work gets a turn, and a `waitUntil` whose condition is already true returns at once — so "nothing was shown" would pass without anything being read.

## What to test

- **Every state transition** a ViewModel makes, and **every failure path next to its success path**.
- **Every navigation call** a ViewModel makes through the router.
- **A guard is tested with an input it refuses**, not only one it accepts: `onAlertDismiss(_:)` with an alert that was already replaced, a pick that is no longer current. Otherwise the tests pass without the guard.
- **Parsers on fixtures**: real HTML / JSON saved under `Tests/<Target>Tests/Fixtures/`, loaded with `Bundle.module`.
- **Decoding of unknown values**: one unknown value → `unsupported`, the rest of the list still decodes, the value survives being written back, and a `warning` with the element's id is logged — once — at every nesting level (assert with `LogRecorder`).
- **What was saved, not what was said**: after a save, read the data back from the client (`.preview(_:)` kept in a variable) instead of trusting an analytics flag or a router call.
- **Pure logic in components** (like collapse policies), not their pixels.

## What not to test

The compiler: synthesized `Equatable` / `Hashable`, default values you wrote, an `init` that only assigns. Test what *our* code decides.

A check that can't fail: `!String(localized:).isEmpty` (a missing key comes back as the key) — compare real values in a given locale instead.

A helper that takes `locale:` is checked with an **exact value in a language that isn't the test host's** (Ukrainian: `"14 БЕР"`, `"450₴"`): an English check, or "contains 14", passes even when the helper ignores `locale:`.

## Style

- `@Test(arguments:)` for the same check over several inputs — over a local enum with a `switch` when every operation must fail the same way, each case naming its expected error, so a new operation can't be added without it.
- `#require` instead of force unwrapping: `let first = try #require(viewModel.wishlists.first)`.
- Test names say the behaviour: `showsEmptyStateWhenThereAreNoWishlists`, not `testState1`.
- **A test file is named after what it tests**: one type's suite per file (`CalendarDayTests.swift`), or a feature's ViewModel suites in `<Name>FeatureTests.swift`. Never a suite hidden in a file named after something else.

## Running

- A KIT brick: `swift test` in its folder.
- An app package or the app: `xcodebuild test` with the scheme and simulator from the app's `CLAUDE.md`. A new test target goes into the app's scheme and its test plan (`UnitTests.xctestplan`) too, or the app's test run never runs it.
- Done means: build with zero warnings, all tests green.
