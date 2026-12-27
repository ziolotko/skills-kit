---
lenses: [concurrency]
---
# Example: Work that finishes after an `await` overwrites the person's pick

## Context

A new wishlist suggests a colour the other lists don't use yet. The suggestion needs the lists, so it waits for them; meanwhile the colour row is already on screen and tappable.

## Code

```swift
private func suggestColor() async {
  guard let lists = try? await wishlistsClient.wishlists().firstElement else { return }
  draft.color = WishlistColor.suggested(after: lists)
}
```

## Finding

```
### CONCURRENCY-1 [must] A late suggestion replaces the colour the person tapped
- where: `Features/Sources/WishlistsFeature/WishlistFormViewModel.swift:215-221`
- backed by: `concurrency.md → ViewModels and views` ("Work that finishes after an `await` never overwrites what the person changed meanwhile")
- evidence: `draft.color = WishlistColor.suggested(after: lists)` runs after the `await`, whatever `onColorTap(_:)` did meanwhile
- why it matters: with a slow read, the person taps green, the lists arrive and the swatch jumps to the suggested colour. The list is saved in a colour they didn't choose — with nothing to tell them why.
- suggestion: `onColorTap(_:)` records `hasPickedColor = true`; after the `await`, `guard !hasPickedColor else { return }`.
- confidence: high
```

## Why this matters

- **Severity** `must`: the app replaces the person's choice.
- Read every line after an `await` as running later, maybe much later: what could the person have changed by then?
