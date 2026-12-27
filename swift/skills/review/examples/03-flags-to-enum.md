---
lenses: [structure]
---
# Example: Parallel flags that allow impossible states

## Context

"My lists" loads the person's lists from a stream: it shows a spinner, then the lists or an error.

## Code

```swift
private(set) var isLoading = false
private(set) var wishlists: [Wishlist] = .empty
private(set) var loadFailed = false
```

## Finding

```
### STRUCTURE-1 [should] Three properties describe one state
- where: `Features/Sources/WishlistsFeature/WishlistsViewModel.swift:12`
- backed by: `type-driven-design.md → 1. One enum, not optionals and flags`; `mvvm.md → ViewModel` ("State is one enum")
- evidence: `isLoading`, `wishlists`, `loadFailed` are set independently
- why it matters: "loading, failed and showing wishlists" is representable, so the view has to guess which wins — and every new branch adds another combination to get wrong.
- suggestion: `enum State { case loading, loadFailed, loaded(Content) }` and `enum Content { case empty, wishlists([Wishlist]) }` with `private(set) var state: State = .loading`; the view switches over it.
- confidence: high
```

## Why this matters

The fix makes the bug class impossible rather than fixing one instance — the best kind of finding.
