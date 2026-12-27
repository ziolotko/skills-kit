---
lenses: [structure]
---
# Example: A second way to inject a dependency

## Context

A change adds photo saving to the wish screen. Every other dependency in the app is a client target in `Domain/Sources/Clients/` read through `@Dependency`.

## Code

```swift
@Observable
final class WishViewModel {
  private let photoStore: PhotoStore

  init(photoStore: PhotoStore = .live) {
    self.photoStore = photoStore
  }
}
```

## Finding

```
### STRUCTURE-1 [should] A second way to inject a dependency
- where: `Features/Sources/WishFeature/WishViewModel.swift:14`
- backed by: `clients.md → Every dependency is a client`; `mvvm.md → ViewModel` ("never passed into init"); principle "One way to do a thing"
- evidence: `init(photoStore: PhotoStore = .live)` — the brick is injected through `init` with a live default
- why it matters: nothing else in the app injects this way, so tests and previews now have two mechanisms to override, and the live default means a preview silently writes real files. `WishPhotosClient` already wraps `KitPhotoStore` for exactly this.
- suggestion: `@ObservationIgnored @Dependency(\.wishPhotosClient) private var wishPhotosClient`, and drop the init parameter. If init injection is meant to replace `@Dependency` app-wide, that's a decision for `DECISIONS.md` and a migration, not one ViewModel.
- confidence: high
```

## Why this matters

- In change mode the reviewer only sees the new ViewModel; the finding exists because it looked up **how the rest of the app injects** (the precedent step). Without that, the code looks perfectly reasonable on its own.
- The finding asks the real question — *do you mean to introduce a new pattern?* — instead of only citing the rule.
