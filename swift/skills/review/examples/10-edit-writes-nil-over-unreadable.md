---
lenses: [concurrency]
---
# Example: An edit writes `nil` over a value this version can't read

## Context

A wish is stored as `StoredWish`. A price in a currency this version doesn't know decodes to `nil` for the form (golden rule 1: the wish still loads). Saving the form applies the draft to the stored wish.

## Code

```swift
mutating func apply(_ wish: WishDraft.Valid) {
  title = wish.title
  setPhoto(wish.photo)
  price = wish.price.map(StoredMoney.init)
  link = wish.link
  note = wish.note
  details = wish.details.isEmpty
    ? nil
    : wish.details
}
```

## Finding

```
### CONCURRENCY-1 [must] Renaming a wish erases a price this version can't read
- where: `Domain/Sources/Clients/WishlistsClient/Storage/StoredWish.swift:50-61`
- backed by: `error-handling.md → The golden rule` ("A change writes back only the fields it changed, so a value this version can't read survives an edit of another field")
- evidence: `price = wish.price.map(StoredMoney.init)` — the form's `nil` replaces the stored price even when the person never touched it
- why it matters: the form shows no price for the unreadable one, the person edits the title, and the price is gone from the file — also for the newer version that could read it. Data is lost without a sign.
- suggestion: write the price only when it changed: `if wish.price != price.flatMap(Money.init) { price = … }`, as `StoredSettings.update` does.
- confidence: high
```

## Why this matters

- **Severity** `must`: silent data loss.
- Every field a form can't show is a field the form can erase. When a stored type reads lossily, check how it writes.
