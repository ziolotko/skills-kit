---
paths:
  - "**/*.swift"
---
# Code Style

SwiftFormat takes care of the plain formatting and `/sk:review` checks the rest. Run it before calling work done. The rules hold for command-line tools too (`args-lint`), with two exceptions: a tool prints its output, and it links no brick, so it writes `[]`, `" "` and `0`:

```bash
swiftformat .
```

## Formatting

- **2-space indentation**, **120 characters** max per line.
- **Sorted imports**, and every import is used.
- **No explicit `self`** unless the compiler requires it.
- **No trailing commas** after the last element of multiline lists and arguments.
- **A computed property that is one short expression** takes one line: `var isEmpty: Bool { wishes.isEmpty }`.
- **An attribute with arguments sits on its own line** above the property; an attribute without arguments stays on the same line:

```swift
// CORRECT
@Environment(\.isEnabled)
private var isEnabled

@ObservationIgnored
@Dependency(\.logger[.wishlistsFeature])
private var logger

@State private var count = Int.zero

// WRONG
@Environment(\.isEnabled) private var isEnabled
```

### 2+ arguments, parameters, cases or ternary branches → one per line

SwiftFormat wraps `case`s (`wrapSwitchCases`, `wrapEnumCases`) but only the arguments of lines that overflow; `/sk:review` checks arguments, parameters, associated values and ternary branches on the syntax tree with `args-lint`, so a nested call or a string can't hide a line — and `args-lint --fix` wraps them, then `swiftformat` indents.

```swift
// CORRECT
.frame(
  maxWidth: .infinity,
  alignment: .leading
)

case .debug,
     .info:
  .info

let title = isEditing
  ? "Edit list"
  : "New list"

func cardView(
  list: Wishlist,
  isSelected: Bool
) -> some View

// WRONG
.frame(maxWidth: .infinity, alignment: .leading)
case .debug, .info: .info
let title = isEditing ? "Edit list" : "New list"
```

These stay on one line: a short ternary passed as an argument (`.opacity(isActive ? 1 : .zero)`), single-argument calls, and calls of `min`, `max`, `padding`, `ForEach`, `environment`, `toolbar` and `GridItem` (`.padding(.horizontal, Spacing.screen)`, `ForEach(items, id: \.self)`, `.environment(\.locale, locale)`, `.toolbar(.hidden, for: .navigationBar)`, `GridItem(.flexible(), spacing: Spacing.small)`), patterns (`case let .unreadableWish(id, wishlistId):`), interpolations (`"\(id, privacy: .public)"`) and short tuples (`(width, height)`). A data table — tokens, keyframes — where each row is one call reads better as a table: `// args-lint:off` above its rows (only the rows, not code next to them), with a comment saying why, and `// args-lint:on` after them; `args-lint` reports a declaration inside the region.

## Naming

- **One concept, one name — everywhere, guaranteed.** A concept is spelled the same in every place it appears: module, folder, file, type, test target and test suite, route and sheet case, dependency accessor, log category, analytics factory, doc and rule. `Wishlist` → `WishlistsFeature`, `WishlistView`, `WishlistCard`, `Route.wishlist`, `.newWishlist`, `\.wishlistsClient`, `.wishlistsFeature`, `wishlists.empty.title`, `wishlist_created` — never `ListsFeature` next to `WishlistsClient`. A name that clashes with a system type (`List` is SwiftUI's) is never used for our concept.
  - **Renaming is one change**: code, folders, files, tests, `Package.swift`, the scheme and test plan, docs and rules together. Before calling it done, search the old name across the project and KIT (whole words *and* prefixes, e.g. `ListCard` in `ListCardView`) and leave no hit outside historical logs.
  - **A new name is checked against its neighbours** before it is written: the module, its folder and the types beside it already set the word.
  - **The only exception is data already stored or sent by a released version**: JSON keys of saved files and the server API, which change only with a migration. String Catalog keys (`wishlists.empty.title`) and analytics names (`wishlist_created`, screen `wishlist_new`) follow the rule like any other name. Local variables may be short (`list`) where the type says the rest.
- **`Id`, never `ID`**: `Wishlist.Id`, `wishlistId`.
- **A count is named `<thing>Count`**: `wishCount`, `wishlistCount` — never the plural alone (`wishes: Int`), which reads as the things themselves.
- **American English** in identifiers and keys: `color`, `favorites`, `canceled` — never `colour`, `favourites`. (Comments and docs may write either; UI text follows each language.)
- **User intents are present tense**: `onAppear()`, `onSaveTap()`, `onDeleteConfirm()`, `onPhotoPick(_:)` — not `onSaved`, `didTapSave`, `onPhotoPicked`.
- **A static and an instance member of one type never share a name** (`AppSettings.newInstall`, not a static `initial` next to an instance `initial`).
- **Catalog keys of a multi-word concept are lowercase and joined**, like the type's words: `wishform.*`, `wishlistform.*`, `aboutme.*`, `addwish.*`.
- **A type is named by what it is in the domain**, not by its job: `WishlistsClient`, not `WishlistManager` / `DataHelper` / `WishlistHandler`.
- **Types of one entity share its name as a prefix**, so they sort together: `Wish`, `WishDraft`, `WishPhoto`, `WishLocalPhoto`, `WishFormMode`; `Wishlist`, `WishlistColor`, `WishlistDraft` — never `DeletedWish` next to `WishDraft`.
- **A view's name describes the view**, not the screen it first appeared on: `PriceSticker`, not `WishCardPriceView`.
- **One view per file, nothing else in it**: a file with a SwiftUI view is named `<Idea>View.swift` (`ChipView.swift`, `WishlistCardView.swift`, `ProfileView.swift`) and holds only that view and its small private parts. Its data (`Props`) lives in `<Idea>Model.swift` next to it; other models too (`TabBarItemModel.swift`, `LaunchTimelineModel.swift`). Type names stay as they are (`WishlistCard`, `WishlistCard.Props`) — the rule is about files. ViewModels keep `<Name>ViewModel`. Never a grab-bag file like `Chrome.swift` or `Stickers.swift`; button styles each get their own file too, in `Components/ButtonStyles/` (`PillButtonStyle.swift`, …).

## Types

- **`final class`** always, unless inheritance is genuinely needed.
- **`.empty`** instead of `""`, `String()`, `[]`, `[:]` (from `KitFoundation`); **`.zero`** instead of `0` where the type has it.
- **`.space`** and **`.newline`** instead of `" "` and `"\n"` (from `KitFoundation`), e.g. `joined(separator: .space)`. Never to build user-facing sentences — those come whole from the String Catalog.
- **Every `case` has its own line**, `CodingKeys` too.
- **Something you ask is a `var`, something you do is a `func`**: `var hasWishes: Bool`, not `func hasWishes() -> Bool`. A question with arguments, or one that is `async` or can throw, is a `func` as well; so is every action (`launch()`, `registerFonts()`, `dismissSheet()`).
- **A type's constants sit together in one nested `enum Constants`**, first in the type that uses them, never as loose `static let`s among its members or at file level: `Constants.photoSize`, not `Self.photoSize`. It is `private` unless another type reads it.
  - **`Limits` instead, when they limit a value** and others check against them: `WishDraft.Limits.maxTitleLength`.
  - **Not constants of a type**, so they stay where they are: a caseless enum that is itself the list (`Spacing`, `Palette`, `TabBarMetrics`, `LaunchTimeline`); a named value of the type (`AppSettings.newInstall`, `Logger.noop`, `LogCategory.wishFeature`); a dependency key's values. Sample data of a preview or a catalog goes in `enum Samples` the same way.
  - A generic type can't store statics: its `Constants` holds computed ones (`static var separatorThickness: CGFloat { 1 }`).
- **A memberwise init comes from `@Init`** (`KitMacros`), never hand-written — in apps and in KIT bricks alike: `@Init public struct Props { … }`, `@Init public struct WishlistsClient { … }`. Defaults live on the properties (`private var fill: Color = Palette.sun`); an optional `var` defaults to `nil`. Write an `init` by hand only when:
  - it does more than assign (validation, parsing, building state);
  - the first argument has no label (`Chip("Бавовна")`, `AnalyticsEvent("wishlist_created")`);
  - the type has property wrappers (`@Binding`, `@State`, `@Dependency`) — SwiftUI views with bindings, ViewModels;
  - a default would turn a public `let` into a `var` (`Logger(subsystem:category:destinations:)`);
  No other macro libraries without approval.
- **An init narrower than the type is `@Init(_:)`**: a parsed type only its parser may build takes `@Init(.fileprivate)` (`WishDraft.Valid`, reachable only through `validated()`), never a hand-written `fileprivate init`.

## Safety

- **No `!`, `as!`, `try!`** — see `error-handling.md`.
- **SwiftUI property wrappers are `private`**: `@State private var count`; `@Environment(\.locale)` with `private var locale` on the next line.

## Resources: always from catalogs, never literal

- **No hardcoded colors**: no `Color(red:green:blue:)`, `UIColor(red:…)`, hex strings, `#colorLiteral`. Every color is a named color in the design system's `Colors.xcassets` with light and dark variants.
- **No resource names as strings**: inside the design system use the symbols Xcode generates from asset catalogs — `Color(.ink)`, `Image(.zebraUnplugged)`; never `Color("ink")` or `Image("zebra")`. Those symbols are internal to their package, so features use the design system's public tokens (`Palette.ink`, `Illustration.zebraUnplugged`). SF Symbols too: the design system lists every symbol the app uses in `enum Symbol` — `Image(symbol: .chevronLeft)`, `Label(.title, symbol: .photo)`, components take `symbol: Symbol` — never `Image(systemName: "…")` or a `systemImage: String` parameter.
- **Fonts only through the design system's typography**, never `.font(.custom("Unbounded", …))` in a feature.
- **Identifiers are typed, not strings**: `matchedGeometryEffect(id: GeometryID.selection, in:)` with a small private `enum GeometryID: Hashable`; the same for scroll targets, focus fields, accessibility identifiers.
- **Text only from String Catalogs** — see `localization.md`. Exception: sample data in `#Preview` / `#if DEBUG` code (see `design-system.md`).

## Logging

- **No `print`, `debugPrint`, `NSLog`, `os.Logger`** in product code. Use `@Dependency(\.logger[.category])` — see `logging.md`.

## Comments

- **Comments are in English only**, in every app and brick — doc comments, inline comments, `MARK`s. UI text in a comment is quoted by its English value (`/// "My lists" — the first screen`), never the Ukrainian one.
- **A comment adds something the code can't say.** If a better name would do, rename.
- **`///` is for what a caller can't see from the signature**: an invariant, a unit, a side effect, a thread, a trap. Public API of a KIT brick gets them where a user would otherwise have to read the implementation.
- **A doc comment that names where something is used changes with that use** — or doesn't name it.
- **Inline comments explain why**, never what. The one mandatory comment is the justification of a `try?` (`error-handling.md`).
- **No `// MARK:`** unless a file is genuinely long (> 200 lines) with several responsibilities.
- **No `TODO`, `FIXME`, placeholders or stubs.** Write the complete thing or don't write it.
- **A deliberately temporary piece says so**, not with `TODO`: its doc comment starts a `- Important: **Temporary.**` paragraph naming what replaces it and when, and its README and the app's docs say the same (example: `KitStorage` until real persistence or the server).
