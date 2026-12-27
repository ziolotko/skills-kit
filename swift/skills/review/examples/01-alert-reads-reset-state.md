---
lenses: [concurrency, swiftui]
---
# Example: An alert's button reads state the alert already reset

## Context

Deleting a wishlist asks for confirmation. The view binds the alert to `pendingDeletion` and the button starts a task.

## Code

```swift
.alert(
  .wishlistsDeleteTitle,
  isPresented: $isConfirmingDeletion
) {
  Button(role: .destructive) {
    Task { await viewModel.onDeleteConfirm() }   // reads viewModel.pendingDeletion
  } label: {
    Text(.commonActionDelete)
  }
}
```

## Finding

```
### CONCURRENCY-1 [must] Delete confirms but deletes nothing
- where: `Features/Sources/WishlistsFeature/WishlistsView.swift:88`
- backed by: `mistakes.md → Journal` ("An alert's button that starts a Task must not read the state the alert is bound to")
- evidence: `Task { await viewModel.onDeleteConfirm() }` — the intent reads `pendingDeletion`
- why it matters: closing the alert resets its binding synchronously, before the task runs, so the intent finds `nil` and returns. The user taps «Delete» and the wishlist stays — with no error.
- suggestion: present with `alert(_:isPresented:presenting:)` and pass the value in: `onDeleteConfirm(wishlist)`.
- confidence: high
```

## Why this matters

- **Severity** `must`: a silent failure of a destructive action.
- It's in the journal because it has already happened once. A finding that repeats the journal is always worth a rule gap proposal: here, a test that confirms deletion through the intent with the value passed in.
