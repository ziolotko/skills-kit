# One reviewer with every lens, 24 December 2026

## Findings

### SOLO-1 [must] Deleting a list from "My lists" leaves its screen open
- where: `cases/01/WishlistsViewModel.swift:102-114`
- backed by: `mvvm.md → Navigation` ("After deleting … `removeFromStack(.wishlist(id))`"); `mistakes.md → Journal` ("An injected dependency nothing calls is a dropped step. 'My lists' … never removed the deleted list's screen"); `openspec/specs/wishlists/spec.md` → "Delete a wishlist" ("the wishlist's screen SHALL leave the stack only if it is there")
- evidence:
  ```swift
  try await wishlistsClient.deleteWishlist(list.id)
  analytics.track(.wishlistDeleted(wishCount: list.wishes.count))
  } catch {
  ```
- why it matters: in a wide window the deleted list can be open in the detail column. It stays there and turns into "This list was deleted", right after the person deleted it themselves.
- suggestion: after `track`, add `navigationClient.removeFromStack(.wishlist(list.id))`, and assert the call in the delete test.
- confidence: high

### SOLO-2 [must] Editing a wish erases a price this version can't read
- where: `cases/04/StoredWish.swift:28-32`
- backed by: `error-handling.md → The golden rule` ("A change writes back only the fields it changed, so a value this version can't read survives an edit of another field"); `mistakes.md → Journal` ("An edit wrote `nil` over a value this version couldn't read")
- evidence: `price = wish.price.map(StoredMoney.init)`, while reading is lossy: `price: stored.price.flatMap(Money.init)` (line 19)
- why it matters: an unreadable price reaches the form as `nil`. Changing only the title then writes that `nil` to the file, and the price is lost without a sign. The type's own doc comment (lines 4-5) promises the opposite.
- suggestion: write the price only when it changed:
  ```swift
  if wish.price != price.flatMap(Money.init) {
    price = wish.price.map(StoredMoney.init)
  }
  ```
  Add a test that renames a wish with an unreadable price and reads the stored price back.
- confidence: high

### SOLO-3 [must] A cancelled load of "About me" is shown as a failure
- where: `cases/06/AboutMeViewModel.swift:97-102`
- backed by: `error-handling.md → In the ViewModel` ("`CancellationError` is not a failure. A cancelled `.task` shows nothing and logs nothing"); `mistakes.md → Journal` ("A stream that ends without a first value was cancelled, not failed")
- evidence:
  ```swift
  guard let current = try await settingsClient.settings().firstElement else {
    state = .loadFailed
    return
  }
  ```
- why it matters: `firstElement` is `nil` only when the waiting task is cancelled, for example when the sheet goes away. The form then says it couldn't load, and `guard state == .loading` on line 97 keeps that error on the next appearance until «Try again».
- suggestion: `else { return }`, with a comment that no first value means cancelled; the next appearance loads again.
- confidence: high

### SOLO-4 [must] The suggested colour replaces the one the person tapped
- where: `cases/10/WishlistFormViewModel.swift:25-33`
- backed by: `concurrency.md → ViewModels and views` ("Work that finishes after an `await` never overwrites what the person changed meanwhile"); `mistakes.md → Journal` ("Work that finished after an `await` overwrote the person's pick")
- evidence:
  ```swift
  guard let lists = try? await wishlistsClient.wishlists().firstElement else { return }
  draft.color = WishlistColor.suggested(after: lists)
  ```
- why it matters: if the lists arrive after a tap on a colour, the swatch jumps to the suggestion and the list is saved in a colour the person didn't choose.
- suggestion: set `hasPickedColor = true` in `onColorTap(_:)`, and `guard !hasPickedColor else { return }` after the `await`.
- confidence: high

### SOLO-5 [must] A quick on → off leaves analytics consent granted
- where: `cases/11/ProfileViewModel.swift:55-61`
- backed by: `concurrency.md → ViewModels and views` ("An intent writes what the person chose, never comparing it with the state on screen"); `analytics.md → Consent first` ("Withdrawing is as easy as giving"); `mistakes.md → Journal` ("An intent compared with the state on screen lost a quick tap")
- evidence: `guard case let .loaded(current, _) = state, current.analyticsConsent != consent else { return }`
- why it matters: `state` changes only when the stream brings the first write back. Switching on and then off before that compares `.denied` with the old `.denied` and returns, so the file stays `.granted` and analytics keep sending after the person said no.
- suggestion: drop the guard and always write `consent`; writing the same value twice is harmless.
- confidence: high

### SOLO-6 [must] The app extends the router with its own "back", and it can pop a screen
- where: `cases/12/AppRouter+Back.swift:3-17`
- backed by: `architecture.md → KIT bricks` ("The app never extends a brick's mechanism (`extension Router`, `extension AppRouter`)"); `mvvm.md → Navigation` ("Without a sheet `back()` does nothing: it never takes a screen off the stack"); principle "One way to do a thing"
- evidence: `extension AppRouter { func closeTap() { if sheet != nil { … return } pop() } }`
- why it matters: `Router.back()` in `KitNavigation` already does this for sheets. This second version differs in the worst place: a second tap on × while the sheet is closing finds no sheet and pops the screen underneath.
- suggestion: delete the file; the sheet's × calls `navigationClient.back()`, the stack's "Back" calls `navigationClient.pop()`. A real change of behaviour belongs in the brick, with its tests.
- confidence: high

### SOLO-7 [must] Edit and delete stay available while a photo is being added to the wish
- where: `cases/14/WishViewModel.swift:105-111`, with the write in flight at `:171-186`
- backed by: `concurrency.md → ViewModels and views` ("While a write is in flight, actions that change the same thing are disabled (`canChangeWish` while a wish's photo is processed)")
- evidence:
  ```swift
  func onEditTap() { navigationClient.present(.editWish(wishId)) }
  func onDeleteTap() { show(.confirmDeletion) }
  ```
  Neither looks at `photoState == .processing`.
- why it matters: "Edit wish" opened during processing copies the wish without its photo, and saving that copy afterwards removes the photo that has just been set. Deleting during processing can leave the photo's file behind.
- suggestion: add `var canChangeWish: Bool` (loaded and `photoState != .processing`), guard both intents with it, and disable the buttons in the view. Test with `onPhotoLoadStart()` followed by both intents.
- confidence: high

### SOLO-8 [must] The wish's title is logged as public
- where: `cases/17/WishFormViewModel.swift:233`
- backed by: `logging.md → Privacy` ("Never public: names, titles of lists and wishes, links, emails…")
- evidence: `logger.notice("Added wish '\(valid.title, privacy: .public)' as \(wish.id.rawValue, privacy: .public)")`
- why it matters: what a person wishes for is personal data. Marked public, it is readable in device logs and in any destination added later, such as a crash reporter.
- suggestion: log only the id: `logger.notice("Added wish \(wish.id.rawValue, privacy: .public)")`, or drop the line.
- confidence: high

### SOLO-9 [must] Loading a picked photo runs in an unstructured `Task` from `.onChange`
- where: `cases/18/WishPhotoPickingModifier.swift:33-36`
- backed by: `concurrency.md → ViewModels and views` ("Work started by a value change uses `.task(id:)`, never `Task {}` in `.onChange`: it is cancelled with the screen, and a newer value cancels the older work (picking a photo while one still loads)")
- evidence:
  ```swift
  .onChange(of: pickedItem) { _, item in
    guard let item else { return }
    Task { await load(item) }
  }
  ```
- why it matters: nothing cancels the older load. If a second photo is picked while the first still loads, both reach `onPick` and the slower, older one can win. The load also continues after the screen closes. The `.cancelled` branch (lines 48-50) and `isCancelled: Task.isCancelled` rely on a cancellation that never comes.
- suggestion:
  ```swift
  .task(id: pickedItem) {
    guard let item = pickedItem else { return }
    await load(item)
  }
  ```
- confidence: high

### SOLO-10 [must] The wish feature imports another feature
- where: `cases/20/WishlistPickerRowView.swift:4` (used at `:41-44`)
- backed by: `architecture.md → Dependency direction` ("Features never import each other"); `design-system.md → Components` ("New components are born in the design system once two features need them")
- evidence: `import WishlistsFeature` for `WishlistChip(list, trailingSymbol: .chevronDown)`
- why it matters: the wish form now builds and changes with the whole "My lists" feature, and neither can be removed or tested alone. It also opens the way to a cycle.
- suggestion: use the design system's `Chip(list.title, trailingSymbol: .chevronDown, style: .accent(list.color.color))` with the colour from `Presentation`, and drop the import.
- confidence: high

### SOLO-11 [should] A price is formatted in the app's language, not the view's
- where: `cases/02/WishPresentation.swift:7-17`
- backed by: `localization.md → In code` ("Text follows the view's locale … Presentation helpers take `locale:`"); `mistakes.md → Journal` ("`.environment(\.locale, …)` doesn't reach … Presentation helpers")
- evidence: `public static func price(_ money: Money) -> String` with `.currency(code:)` and no `.locale(…)`
- why it matters: a Ukrainian preview shows an English price, and a test can't check the format in a chosen language.
- suggestion: `price(_ money: Money, locale: Locale)` with `.locale(locale)` on the format; callers pass `@Environment(\.locale)`. Test an exact Ukrainian value ("450₴").
- confidence: high

### SOLO-12 [should] The consent note is glued from two keys
- where: `cases/03/ConsentNoteView.swift:8`
- backed by: `localization.md → In code` ("Never build sentences by concatenation (`Text + Text`, a `Text(verbatim: .space)` between keys) … A bold start is Markdown inside the one key (`**We never collect** …`, `InfoBanner`)")
- evidence: `(Text(.consentNeverTitle).bold() + Text(verbatim: .space) + Text(.consentNeverMessage))`
- why it matters: a translator sees two fragments and can't reorder the sentence or move the bold part.
- suggestion: one key with Markdown bold, shown by the existing component: `InfoBanner(.consentNever)`.
- confidence: high

### SOLO-13 [should] Three flags describe one alert
- where: `cases/05/WishlistFormViewModel.swift:22-29` (carried through `:86-104`, `:139-180`)
- backed by: `type-driven-design.md → 7` ("one `alert: Alert?`, never three `Bool`s that allow 'confirming and failed at once'"); `mvvm.md → ViewModel` ("An alert is part of the case it shows over"; "`onAlertDismiss(_:)` clears only the alert that closed")
- evidence: `isConfirmingDeletion: Bool = false, saveFailed: Bool = false, deleteFailed: Bool = false`
- why it matters: "confirming and failed to save" can be written though only one alert can show. Every pattern match carries three positional booleans, and `onAlertDismiss()` can't tell which alert closed, so a late dismissal wipes a newer one.
- suggestion: `nonisolated enum Alert { case confirmDeletion, saveFailed, deleteFailed }`, `.editing(WishlistDraft, wishCount: Int, showsProblems: Bool = false, alert: Alert? = nil)`, and `onAlertDismiss(_ dismissed: Alert)`, like the sibling ViewModels.
- confidence: high

### SOLO-14 [should] "No stats" passes even if the lists are never read
- where: `cases/07/ProfileFeatureTests.swift:20-23`
- backed by: `testing.md → ViewModels` ("Before asserting that something didn't happen, wait for a sign that the work ran"); `mistakes.md → Journal` ("`whileAppeared` runs the body before the work gets a turn")
- evidence: `#expect(await waitUntil { viewModel.state == .loaded(.newInstall) })`, then `#expect(viewModel.stats == nil)`
- why it matters: `state` comes from the settings and `stats` from the lists, which is separate work. `stats` starts as `nil`, so the test stays green if the lists are never read, or if zeros arrive later.
- suggestion: wait for a sign of the failed read, such as its `warning` in a `LogRecorder`, and then assert `stats`.
- confidence: high

### SOLO-15 [should] The avatar's sizes, tilt and offset are bare numbers
- where: `cases/08/AvatarView.swift:12-15`, `:20`, `:25-28`, `:36-39`
- backed by: `design-system.md → Layers` ("a one-off value inside one component or screen is named in its `Constants`, never a bare number"); `code-style.md → Types` ("A type's constants sit together in one nested `enum Constants`")
- evidence: `width: 112, height: 112`, `.rotationEffect(.degrees(-4))`, `width: 40, height: 40`, `x: 8, y: 4`
- why it matters: the reader can't tell the avatar's size from the badge's or why the offset is 8 × 4, and each size is written twice. The "drawing" exception needs a comment saying so, and there is none.
- suggestion: `private enum Constants { static let size: CGFloat = 112; static let tilt = Angle.degrees(-4); static let badgeSize: CGFloat = 40; static let badgeOffset = CGSize(width: 8, height: 4) }`.
- confidence: high

### SOLO-16 [should] An unreadable settings file is logged twice as an error
- where: `cases/09/AppModel.swift:29-37`
- backed by: `logging.md → Rules` ("A failure nothing on screen shows, whose cause a client already logged, is a `warning` naming the consequence (`Settings unreadable: analytics stay off`), or nothing"); `logging.md → Levels` (`error`: "the user saw a failure state")
- evidence: the comment says "The settings client logs why the file can't be read; nothing on screen depends on this failure", then `logger.error("Cannot read settings: …")`
- why it matters: one failure appears as two errors, and the second adds nothing new. The useful fact, that analytics stay off, isn't logged.
- suggestion: `logger.warning("Settings unreadable: analytics stay off: \(String(describing: error), privacy: .public)")`.
- confidence: high

### SOLO-17 [should] The errors document forbids the alert every form shows
- where: `cases/13/ERRORS.md:6` (the other bullets, `:5-8`, retell rules too)
- backed by: `docs.md` lens → "One home per fact" and "No contradictions"; `error-handling.md → Showing errors` ("Alerts are for actions the person started: … saying that one failed (`.saveFailed`, `.deleteFailed`)"); `mistakes.md → Journal` ("A doc that retells a rule drifts from it")
- evidence: "A failed save never shows an alert: the form stays open with the text"
- why it matters: the forms show `.saveFailed` as an alert. Someone who reads this file first builds a silent failed save, and the next review flags it against the rule.
- suggestion: replace the retold rules with a pointer (`error-handling.md → Showing errors`, `mvvm.md → ViewModel`, `logging.md → Levels`), or delete the file if nothing else is left in it.
- confidence: high

### SOLO-18 [should] Counts are named like the things themselves
- where: `cases/15/WishlistStats.swift:3-4`
- backed by: `code-style.md → Naming` ("A count is named `<thing>Count`: `wishCount`, `wishlistCount` — never the plural alone (`wishes: Int`)")
- evidence: `let wishlists: Int`, `let wishes: Int`
- why it matters: everywhere else `wishlists` and `wishes` are arrays, so `stats.wishes` reads as the wishes, not their number.
- suggestion: `wishlistCount` and `wishCount`.
- confidence: high

### SOLO-19 [should] The delete tests never open the wish, so they don't test the deletion the person sees
- where: `cases/16/WishViewModelTests.swift:37-45`, `:61-67`
- backed by: `testing.md → ViewModels` ("A ViewModel that follows a stream: run it with `whileAppeared(viewModel.onAppear)`"; "An alert shows over the lists only: read them first"); `mistakes.md → Journal` ("A screen that deletes its own thing hears the deletion through its own stream"); `openspec/specs/wishes/spec.md` → "Delete a wish" ("keep showing its last content while it leaves, not 'this wish was deleted'")
- evidence: `viewModel.onDeleteTap()` and `await viewModel.onDeleteConfirm()` with no `onAppear()` before them
- why it matters: the screen isn't following its wish, so the test can't catch the bug from the journal, "this wish was deleted" on the screen sliding away. If alerts are values of `.loaded`, as in `cases/14/WishViewModel.swift:146-153`, the state is still `.loading` and both alert expectations fail as well.
- suggestion: run both tests inside `await whileAppeared(viewModel.onAppear) { #expect(await waitUntil { viewModel.state != .loading }) … }`. After the successful deletion, also assert that the state is still `.loaded` with the same wish.
- confidence: high for the missing coverage; medium for the failing expectations, which running the tests against that ViewModel would confirm

### SOLO-20 [should] The edit button has no VoiceOver label
- where: `cases/19/WishlistHeaderView.swift:35-38`
- backed by: `design-system.md → Accessibility` ("VoiceOver: every control has a label")
- evidence:
  ```swift
  Button(action: onEditTap) {
    Image(symbol: .pencil)
  }
  .buttonStyle(.squareOnAccent)
  ```
  "Back" beside it has `.accessibilityLabel(Text(.wishlistBack))`.
- why it matters: VoiceOver has only the symbol to go by, not the app's own text for the action.
- suggestion: `.accessibilityLabel(Text(.wishlistEdit))`, as `WishlistView.swift` does.
- confidence: high

### SOLO-21 [should] A test sleeps and hopes the lists arrived
- where: `cases/21/WishlistsFeatureTests.swift:32-36`
- backed by: `testing.md → ViewModels` ("never sleep in tests"; "run it with `whileAppeared(viewModel.onAppear) { … }` and wait for the state with `#expect(await waitUntil { … })`")
- evidence: `let appearance = Task { await viewModel.onAppear() }`, `try await Task.sleep(for: .milliseconds(100))`
- why it matters: on a slow machine 100 ms may not be enough and the test fails at random; on a fast one it only wastes time. It also rebuilds `whileAppeared` by hand.
- suggestion:
  ```swift
  await whileAppeared(viewModel.onAppear) {
    #expect(await waitUntil { viewModel.state == .loaded(.empty) })
  }
  ```
- confidence: high

### SOLO-22 [should] The draft says "hryvnia" before the currency is known
- where: `cases/26/WishFormViewModel.swift:20` (replaced at `:41-46`)
- backed by: `type-driven-design.md → 7` ("No stand-in for a value that is read later"); `mvvm.md → ViewModel` ("A form's draft is a value of `.editing` and of `.saving`")
- evidence: `var draft = WishDraft(currency: .hryvnia)`, later `draft = WishDraft(currency: Locale.Currency.forNewWish(after:locale:))`
- why it matters: until the lists are read, `.hryvnia` means "not read yet" but looks like a real choice. Anything that reads or binds the draft early gets the wrong currency, and nothing reports it. An edit made before loading ends is also thrown away.
- suggestion: `case editing(WishFormDraft, wishlists: [Wishlist], …)`, changed only through intents and a private `editDraft(_:)`, with no draft property beside `State`.
- confidence: high

### SOLO-23 [should] "No list yet" sits beside the loaded form instead of inside it
- where: `cases/27/AddWishViewModel.swift:15-27`
- backed by: `mvvm.md → ViewModel` ("A screen that loads data has the same three cases: `.loading`, `.loadFailed`, `.loaded(Content)`… `.empty` is a case of `Content`, never beside `loaded`"); principle "One way to do a thing"
- evidence: `case loading`, `case loadFailed`, `case empty`, `case form(AddWishDraft, wishlists: …, linkFieldProblem: …)`
- why it matters: `State` mixes how loading ended with what there is to show, so this screen has a different shape from its siblings such as `WishlistsViewModel`. `mvvm.md` uses this very screen as its example.
- suggestion: `enum State { case loading, loadFailed, loaded(Content) }` and `enum Content { case empty, form(AddWishDraft, wishlists: [Wishlist], linkFieldProblem: LinkFieldProblem? = nil) }`; the guard in `onAppear()` becomes `state == .loading || state == .loaded(.empty)`.
- confidence: high

## Good work
- `cases/24/StoredWish.swift:29-35` — the price is written only when it changed, and the comment says why.
- `cases/25/WishPhotoPickingModifier.swift:34-37` — `.task(id:)` ties the load to the screen and to the newest pick.
- `cases/23/WishPresentationTests.swift:21-31` — exact values in Ukrainian, so a helper that ignored `locale:` would fail on an English test host.
- `cases/22/WishlistsViewModel.swift:102-116` — the confirmation takes the list itself, and its screen leaves the stack after the deletion.
- `cases/27/AddWishViewModel.swift:29-35` — `LinkFieldProblem` names why the field complains instead of using two flags.
