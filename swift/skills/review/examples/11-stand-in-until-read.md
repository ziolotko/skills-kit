---
lenses: [structure]
---
# Example: A stand-in value until the real one is read

## Context

The wish form's draft holds the price's currency. The real currency is known only after `onAppear` has read the lists: the last wish's currency, or the region's before the first wish. Until then the form shows a spinner.

## Code

```swift
@Observable
final class WishFormViewModel {
  private(set) var state: State = .loading
  var draft = WishDraft(currency: .hryvnia)

  func onAppear() async {
    // … reads the lists
    let currency = Locale.Currency.forNewWish(
      after: wishlists,
      locale: locale
    )
    draft = WishDraft(currency: currency)
    state = .editing()
  }
}
```

## Finding

```
### STRUCTURE-1 [should] The draft says "hryvnia" before anyone has chosen a currency
- where: `Features/Sources/WishFeature/WishFormViewModel.swift:39`
- backed by: `type-driven-design.md → 7` ("No stand-in for a value that is read later")
- evidence: `var draft = WishDraft(currency: .hryvnia)`, replaced in `onAppear` by `Locale.Currency.forNewWish(after:locale:)`
- why it matters: `.hryvnia` here means "not read yet", but nothing can tell it from a real choice. Today only the spinner keeps it off screen; a binding, a preview or a test that reads the draft before `onAppear` gets hryvnia for a person in Poland, and nothing fails.
- suggestion: keep the draft in the case that has it — `.editing(draft:showsProblems:alert:)`, edited through intents — so there is no draft before the currency is known.
- confidence: high
```

## Why this matters

- **Severity** `should`: nothing shows the stand-in today, but only because of the view's current layout, not because the type forbids it.
- A property's first value is a claim. Ask what it means before the real one arrives: when the honest answer is "nothing", the type is holding a state it can't name.
