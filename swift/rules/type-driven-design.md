---
paths:
  - "**/*.swift"
---
# Type-Driven Design

If a combination makes no sense, it shouldn't compile. As soon as something can be in two or more states, it is an enum.

## 1. One enum, not optionals and flags

```swift
// CORRECT
enum State: Equatable {
  case loading
  case loadFailed
  case loaded(Content)
}

enum Content: Equatable {
  case empty
  case wishlists([Wishlist])
}

// WRONG — allows "loading with an error and content"
var lists: [Wishlist]?
var isLoading: Bool
var error: Error?
```

A view has one `switch` over the state, without `default`: a new case then shows every screen that must handle it.

## 2. A meaningful value has its own type

Identifiers are `Tagged` (swift-tagged), so a list id can never be passed where a wish id is expected:

```swift
public struct Wishlist: Sendable, Equatable, Identifiable {
  public typealias Id = Tagged<Wishlist, UUID>
  public let id: Id
}

// WRONG
func move(wishId: UUID, toWishlistId: UUID)
```

The same goes for other meaningful primitives: `Money` (amount + currency), not `Double` + `String`.

## 3. Parse, don't validate

Input is checked once, where it comes in, and the result is a type that can't hold anything else. Nobody downstream has to check again.

```swift
public struct ProductURL: Sendable, Equatable {
  public let rawValue: URL

  public init?(_ string: String) {
    guard let url = URL(string: string), url.scheme == "https" || url.scheme == "http" else { return nil }
    rawValue = url
  }
}
```

## 4. Check at the edge, once

The edge is a server response, a file, a parsed web page or a text field. Past it, a value is what its type says, and a second check is noise.

## 5. Parallel booleans → a set of cases

Several `Bool`s that answer the same question about different things (which screens are on, which permissions are given) become an enum of those things and a `Set` of it. Mixing two of them up is then a compile error.

## 6. A fixed pair is written once

When two things always go together (a screen and its analytics name), the type holds the pair as a property. Call sites that repeat it will disagree one day.

## 7. A `Bool` holds two states that are both real and known

- **"Not known yet" is a third state.** A `false` that also means "not read yet" or "couldn't read" hides a state: make it an enum, or a case of the screen's `State`.
- **Flags that can't be true together are one optional enum.** A screen's alerts and confirmations are shown one at a time: one `alert: Alert?`, never three `Bool`s that allow "confirming and failed at once" — the pattern is in `mvvm.md → ViewModel`.
- **A value that matters in one case of `State` is a value of that case**, not a property beside it: an alert or a form's `showsProblems` next to `State` could be set while the screen still loads. `.editing(showsProblems: Bool, alert: Alert?)` can't.
- **No stand-in for a value that is read later.** A property that starts with a made-up value until the real one arrives (`var draft = WishDraft(currency: .hryvnia)` while `onAppear` picks the currency from the last wish or the region) hides "not read yet" behind a value that looks real: anything that reads it early gets the stand-in, and nothing reports it. The value lives in the case of `State` that has it (`.editing(draft)`), or is optional where the type has no such case. `.empty`, `.zero` and `nil` are stand-ins too when they mean "not read yet" rather than "really empty".
- **Independent facts stay separate properties**: a launch that finished and lists that exist are two facts, and every combination is real.
- **A fact another owner keeps is derived, never copied** into a flag: "the consent sheet is shown" is the router's `sheet`, so `isLaunchVisible` is computed from it.
