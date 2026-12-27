---
paths:
  - "**/*.swift"
---
# Clients and Dependencies

Anything with side effects (storage, network, system APIs, the clock, logging) sits behind a **client**: a struct of `@Sendable` closures. Callers depend on the closures, never on the implementation. DI is `swift-dependencies` (no TCA), used **only in app packages**.

## App client: its own target, three files

**Every client is its own target** in the Domain package, named after it and grouped under `Clients/`: `Packages/Domain/Sources/Clients/WishlistsClient/`, tests in `Tests/Clients/WishlistsClientTests/` (the target sets `path:`). A feature then declares exactly the clients it uses, and the files keep plain names — `Interface.swift`, `LiveValue.swift`, `TestValue.swift` — the same as in a KIT brick. (Two files with one name in one target don't build, so clients never share a target.)

### Folder layout: the three files on top, models in `Models/`

```
<Name>Client/                       (a KIT brick: Sources/Kit<Name>/)
  Interface.swift                   the @Init client struct and its DependencyValues accessor — nothing else
  LiveValue.swift                   the live value, its private implementation and its private log category
  TestValue.swift                   testValue, previewValue, recorders
  Models/
    <Name>Error.swift               one public value type per file, named after it
    <Other>.swift
  Storage/                          the client's file format, if it has one
    Stored<Thing>.swift
```

- **A model is a value the client takes or returns**: errors, requests, results, events, ids, levels. Each lives in `Models/`, one type per file named after the type (a tiny companion, e.g. `LogSource` next to `LogEntry`, may share its file).
- **Implementation helpers stay beside `LiveValue`** (an actor, a cache), not in `Models/`. A client's file format goes in its own `Storage/` folder, one stored type per file together with its mapping (`WishlistsClient/Storage/StoredWishlist.swift`). Each client owns its format: two clients never share a stored type, even a small one (`StoredDay`), so their files can change apart. Lossy decoding comes from `KitCodable`.
- **A module that is only models** (`Models`) needs no `Models/` folder; it groups files by entity instead (`Wishlist/`, `Wish/`, `Values/`, `Settings/`), one type per file — a draft, a photo, a deleted wish each get their own.
- **A client is thin when a brick does the work**: the brick holds the mechanism (`KitPhotoStore` saves files, `KitStorage` keeps a JSON value, `KitNavigation` routes), the client maps the app's types onto it (`WishPhotosClient`: `WishLocalPhoto.Id` ↔ `UUID`, `PhotoStoreError` → `WishPhotosError`). A generic `Navigator<Route, …>` becomes the client through a `typealias` and an internal dependency key (see below).
- **The log category is private to `LiveValue.swift`**, named after the target: `private extension LogCategory { static let wishlistsClient: Self = "WishlistsClient" }`.
- Model file names stay unique within the target — `WishlistsError.swift`, never `Error.swift`.

### Interface.swift

```swift
import Dependencies
import KitMacros
import Models

@Init
public struct WishlistsClient: Sendable {
  public var wishlists: @Sendable () async throws(WishlistsError) -> AsyncStream<[Wishlist]>
  public var createWishlist: @Sendable (WishlistDraft.Valid) async throws(WishlistsError) -> Wishlist
  public var deleteWishlist: @Sendable (Wishlist.Id) async throws(WishlistsError) -> Void
}

public extension DependencyValues {
  var wishlistsClient: WishlistsClient {
    get { self[WishlistsClient.self] }
    set { self[WishlistsClient.self] = newValue }
  }
}
```

### LiveValue.swift

```swift
extension WishlistsClient: DependencyKey {
  public static var liveValue: WishlistsClient {
    let store = FileStore(…)                                // the brick does the work
    let reported = ReportedProblems<StoredProblem>()
    return WishlistsClient(
      wishlists: { … },                                      // read, log new problems once, map
      createWishlist: { … },                                 // one change inside `store.update`
      deleteWishlist: { … }
    )
  }
}
```

### TestValue.swift

```swift
extension WishlistsClient: TestDependencyKey {
  public static var testValue: WishlistsClient {
    WishlistsClient(
      wishlists: { () throws(WishlistsError) in
        reportIssue("Unimplemented: WishlistsClient.wishlists")
        return AsyncStream { $0.finish() }
      },
      createWishlist: { _ throws(WishlistsError) in
        reportIssue("Unimplemented: WishlistsClient.createWishlist")
        throw .unwritable
      },
      deleteWishlist: { _ throws(WishlistsError) in
        reportIssue("Unimplemented: WishlistsClient.deleteWishlist")
      }
    )
  }

  public static var previewValue: WishlistsClient {
    .preview(PreviewData.wishlists)
  }
}
```

- `testValue` is **unimplemented**: every closure reports `"Unimplemented: <Client>.<name>"` and returns an empty value (or throws the client's own error), so a test that calls something it didn't stub fails loudly. Typed-throws closures can't take `unimplemented(…)`.
- `previewValue` is **real behaviour on fake data** (in memory or a temporary folder), so previews are interactive.
- **A data client also offers `.preview(_:)`**: the real client on the given data. Tests use it, keep it in a variable and read the result back from it — asserting what was saved, not what the ViewModel says it did.

## Every dependency is a client

There is no registration module. **Everything the app injects is a client target in `Clients/`** — a domain client (`WishlistsClient`) or a client over a brick (`LoggerClient`, `AnalyticsClient`, `ImageLoaderClient`, `NavigationClient`, `AppDirectoriesClient`). A brick has no `DependencyKey`; its client registers it with the same three files:

```
Clients/LoggerClient/
  Interface.swift    the DependencyValues accessor (`\.logger`)
  LiveValue.swift    `enum LoggerKey: DependencyKey` with the live value
  TestValue.swift    `extension LoggerKey` with testValue and previewValue
```

```swift
// LiveValue.swift
enum LoggerKey: DependencyKey {
  static let liveValue = Logger(
    subsystem: Bundle.main.bundleIdentifier ?? "app",
    destinations: [.console(revealsPrivateValues: BuildConfiguration.isDebug)]
  )
}

// TestValue.swift
extension LoggerKey {
  static let testValue = Logger.noop
  static let previewValue = liveValue
}
```

- **The key is an internal enum** of the client's module, never a conformance of the brick's type: that would be a retroactive conformance of a KIT type to a library protocol.
- **Two kinds of clients, one direction.** *Infrastructure* clients (logger, directories, analytics, image loader, navigation) may use only `LoggerClient`. *Domain* clients (lists, photos, settings) may use infrastructure clients, never another domain client.

## Rules

- **Closures are `@Sendable` and run off the main actor** — no `@MainActor` on a client closure (see `concurrency.md`).
- **Clients throw their own error enum** (see `error-handling.md`), and never expose a brick's type, not even as a payload: the live value logs the brick's error and throws its own case (`.unreadable`, `.unwritable`).
- **A client is a struct of closures**; a client that only hands out configuration may be a plain value instead (`AppDirectories` with its folder URLs).
- **Problems in a stored file are values**: an enum of what this version can't read (`StoredProblem`, ids and codes only), found by a pure `problems` property of the stored type, and logged once through `KitStorage`'s `ReportedProblems` — not inside the mapping, which runs for every subscriber on every change. The mapping to domain values stays pure.
- **A change that can fail is a pure operation** on the stored value returning `Result`, run inside `FileStore.update` through one helper: a failed change writes nothing (`StoredLibrary.updateWish(…)`).
- **A change made from a copy is one client operation.** A ViewModel never reads a value, awaits, and writes the copy back: the client offers an atomic change — `update { $0.analyticsConsent = consent }` (an `inout` closure run inside the store's step) or a narrow operation like `setWishPhoto(id, photo)`.
- **Files the data refers to are counted by the data client.** Cleaning up photo files keeps every id `WishlistsClient.usedPhotoIds()` returns — wishes this version reads and those it keeps raw for a newer one.
- **Clients never import a feature**, and a domain client never imports another domain client; pass data through closure parameters.
- **Environment choices go through a dependency**, never `#if DEBUG` inside a live value, so tests and previews can override them.
- **A live value that imports a heavy SDK directly** (`GoogleSignIn`, a crash reporter) lives in a separate `<Name>ClientLive` target linked only by the app target, never imported by app code; the interface target keeps only `testValue` and `previewValue`. Otherwise every preview downstream breaks.
- **Encoding / decoding** at a boundary uses the client's own configured `JSONDecoder`, not ad-hoc ones in features.
