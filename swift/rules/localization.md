---
paths:
  - "**/*.swift"
  - "**/*.xcstrings"
  - "**/Package.swift"
---
# Localization

Apple-native only: String Catalogs, `LocalizedStringResource`, `FormatStyle`. The app's `CLAUDE.md` lists its languages; every key has a value in each of them.

## Where strings live

- **One catalog per target that shows text**: `Sources/<Target>/Resources/Localizable.xcstrings`. A brick or feature brings its own translations with it.
- **`defaultLocalization: "en"`** in every package that has a catalog. Declare nothing else in `Package.swift`: Xcode picks catalogs up by itself.
- **The app's name and permission prompts** live in the app target's `InfoPlist.xcstrings`.

## Keys

- **Keys describe meaning**, dot-separated, lowercase: `wishlists.empty.title`, `wish.price.placeholder`, `addwish.paste`.
- **Every key has a comment** for the translator: where it appears and what it means.
- **A key belongs to one screen**: its prefix names the screen (`addwish.*`, `wishform.*`, `aboutme.*`). A screen never borrows another screen's key, even for the same words — the translator sees where the text appears, and changing one screen's text never changes another's.
- **Address the person gender-neutrally in Ukrainian**: imperative and future forms («Спробуй», «Передумаєш»), never a past tense that shows gender («ділилася», «зберіг»).
- **Text promises only what the app does now**: a sentence about sharing or reservations waits for the milestone that brings them.
- **Plurals use catalog variations.** Ukrainian needs `one` / `few` / `many` / `other` (1 бажання, 2 бажання, 5 бажань); English `one` / `other`.

## In code

- **Never a bare `Text("wishlists.empty.title")` inside a package**: it looks in the app bundle and shows the raw key.
- **Use the symbols Xcode generates from the catalog**: `Text(.wishlistsEmptyTitle)`, `LocalizedStringResource.wishlistWishesCount(count)`. They are verified to work in packages with main-actor default isolation (Xcode 26.3) and resolve the module's own bundle. A key with a parameter carries its placeholder: `wishlist.wishes.count %lld` → `.wishlistWishesCount(_:)`. The symbols are internal to the module, which is fine: each target owns its catalog.
- **Without a symbol** (a key built at runtime), pass the bundle: `String(localized: key, bundle: .module)`.
- **APIs that take user-facing text** take `LocalizedStringResource`, not `String` (see `TabBarItem`).
- **Text follows the view's locale.** `Text(.key)` and `Text(date, format:)` do by themselves. Text turned into a `String` outside `Text` — for a component that takes a `String`, in a Presentation helper — takes the view's `@Environment(\.locale)`: `resource.resolved(in: locale)` (`KitFoundation`), and Presentation helpers take `locale:`. `String(localized:)` and `AttributedString(localized:)` always use the app's language, so a preview in the other language wouldn't show it.
- **Never build sentences by concatenation** (`Text + Text`, a `Text(verbatim: .space)` between keys); one key with placeholders, so translators can reorder. A bold start is Markdown inside the one key (`**We never collect** …`, `InfoBanner`).
- **A dynamic value in a `LocalizedStringKey` position** (`Text("\(count)")`, `.accessibilityValue("\(x)")`) gets extracted as a bogus key — pass `Text(verbatim:)` or a `String`.

## Numbers, money, dates

Only `FormatStyle`: `.currency(code:)`, `Date.FormatStyle`, `.relative(presentation:)`, `.number`. Nothing is formatted by hand, and nothing assumes the user's region.

## Checking

- The scheme has pseudo-language and double-length runs; long English and Ukrainian strings must not break stickers, buttons or cards.
- Previews show each screen in every app language.
- Translation happens in Xcode while there are two languages. A translation service may come later, once there are more.
