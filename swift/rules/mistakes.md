---
paths:
  - "**/*.swift"
  - "**/Package.swift"
---
# Working Rules and the Mistakes Journal

How an agent works here, and the bugs that taught us something. The journal is the important half: when a bug took real effort to find, its class gets a line at the bottom, so the next session starts out knowing it.

## Before the first edit

- **Open the code you are about to change**, what sits beside it and the rules that apply to it.
- **Look things up, don't guess**: a type or a method exists only once you have seen it.
- **Find how it is done elsewhere** in the app and start from that.
- **Unclear intent is a question**, not a coin toss.

## During the work

- **Build what was asked.** No extra options, layers or "while I'm here".
- **Finished pieces only.** A shared package is used by every app, so it is either complete or not there yet.
- **Leave the neighbours alone**: no drive-by formatting or refactoring.
- **Check what comes from outside** (server, files, web pages, what a person types); inside, rely on the types.
- **Give numbers and addresses a name**; secrets never sit in code.
- **A property nobody reads goes**, together with the code that sets it.
- **A new library is a decision for the author**, one library at a time.

## Before saying "done"

- **It builds without warnings and the tests of every touched module pass.** A red test is a bug to find, never a test to loosen.
- **`swiftformat --lint .` is clean.**
- **Read your own diff** as a reviewer would.
- **Name what you couldn't check.**

## Journal

- **A missing dependency shows up only in the tests.** SwiftPM lets a target import a module that another dependency brings in, so the app builds. The test bundle links only what is declared and fails with `Undefined symbols`: `WishFeature` may use `SettingsClient` for weeks without naming it in `Package.swift`. Declare what you import; `check-imports.py` compares the two.
- **An "unused" import was holding up another file.** Extensions from a module imported in one file can be visible in the whole target, so `WishView.swift` can lean on an import that only `WishFormView.swift` has. Search the target for the module's symbols before deleting an import.
- **Strange keys appear in the String Catalog after a build in Xcode.** `Text("\(wishCount)")` is read as a key, so `%lld` lands in the catalog; a command-line build doesn't do it. Fix the literal first with `Text(verbatim:)`, then delete the key.
- **`ViewThatFits` with a `Spacer` inside always picks the first option.** The spacer accepts any height, so the layout never "doesn't fit". Use a `ScrollView` whose content has the window's height as its minimum.
- **Text that is cut off only for some people.** It depends on their text size and on how long the wish's title is, so it looks random. Check a layout at the largest Dynamic Type sizes with a long title, not only at the default one.
- **An alert's button that starts a `Task` must not read the state the alert is bound to.** Closing the alert resets its binding (e.g. `alert = nil`) synchronously, before the task runs — so «Delete» deleted nothing. Present with `alert(_:isPresented:presenting:)` and pass the value into the intent: `onDeleteConfirm(list)`.
- **Animate a control on its value, not in the tap.** When the bound state changes a moment later (after a save, from a stream), `withAnimation` around the tap never reaches it and the control jumps. Use `.animation(_:value:)` on the control itself.
- **Swift 6.2.4 crashes (signal 6, "Found ownership error") on `catch let SomeError.someCase(value)`** when the call uses typed throws inside an async test. Catch the whole error instead — `let error = await #expect(throws: SomeError.self) { … }`, then `guard case let .someCase(value) = error`.
- **A `@Dependency` declared inside a factory function is read when it is *used*, not when the factory runs.** A client built in a test's `withDependencies` but called later resolved `\.uuid` from the wrong context. In factories, copy the value once — `@Dependency(\.uuid)`, then `var uuidDependency` on the next line, then `let uuid = uuidDependency` — and capture `uuid` in the closures.
- **A rename leaves its old name in examples.** Rule files, skills, plans and doc comments in KIT bricks are copied into code: after a rename, search them too, not only the code. `/sk:review` runs `check-names.py`, since a journal line alone didn't stop it.
- **A `catch` that sets an empty or "not found" state hides a failure.** "New wish" said "create your first list" when the file couldn't be read. A failed load is `.loadFailed`; empty and not-found mean the data was read.
- **A tab the router selects jumped while a tapped one slid**: the animation was in the tap. Second case of "animate on the value" — the router writes the selection too.
- **`#Preview` doesn't expand another file's member macro.** `EmptyStateView.Props(…)` written directly in a `#Preview` body failed with "no accessible initializers" although `@Init` worked everywhere else. Build the sample outside the preview (a property, a view) and use it in `#Preview`.
- **`.environment(\.locale, …)` doesn't reach `String(localized:)`**, Presentation helpers or `@Dependency(\.locale)`: they use the app's language. The "Ukrainian" previews showed English. Resolve in the view's locale (`localization.md`).
- **A sheet sized to its content still scrolls.** At accessibility text sizes the content outgrows the screen: the consent sheet clipped its only two buttons, and it can't be swiped away. Scroll the message; keep the answers in `safeAreaInset(edge: .bottom)`.
- **`whileAppeared` runs the body before the work gets a turn.** "Consent isn't asked on top of another sheet" passed without the settings ever being read. Wait for a sign that the work ran before asserting that something didn't happen.
- **A `.task(id:)` that clears its own id must check it is still the current one.** Clearing the photo pick after loading cancelled a newer pick; not clearing it after a failure stopped the same photo being picked again.
- **A stream that ends without a first value was cancelled, not failed.** `firstElement` is `nil` only when the waiting task is cancelled (the sheet went away); four forms showed that as `.failed` (now `.loadFailed`), and `guard state == .loading` kept the error on the next appearance. Return and leave the state as it is.
- **A screen that deletes its own thing hears the deletion through its own stream.** Deleting a wish from its screen showed "this wish was deleted" on the screen sliding away. The screen remembers its own delete (`isDeletingWish`) and keeps its last content while it leaves.
- **An intent compared with the state on screen lost a quick tap.** The analytics switch skipped the write when the choice matched `state`, which the stream updates only after the first write comes back: a quick on → off left consent granted. An intent writes what the person chose (`concurrency.md`).
- **Work that finished after an `await` overwrote the person's pick.** The suggested colour arrived after a colour was tapped and replaced it. Record the choice (`hasPickedColor`) and check it after the `await`.
- **An edit wrote `nil` over a value this version couldn't read.** The form showed no price for an unreadable one, and saving a new title erased it from the file. A stored edit writes a field only when it changed (`StoredWish.apply`).
- **`.foregroundStyle` before `.overlay` doesn't reach the overlay.** Environment set on a view reaches its children, and an overlay is added after it: a badge's glyph drew in the default colour, white on a white sticker in dark mode. Style the overlay's content itself.
- **A cover's content read stale state, and its "no animation" was lost.** `fullScreenCover(isPresented:)` with the subject in a second `@State` the body never reads opened empty: use `item:`. Another state change in the same turn as a `disablesAnimations` transaction brought the invisible half-second slide back: report the answer in the cover's `onDismiss`.
- **Folding a calendar on every change of its date shut it while the year wheel turned.** The graphical `DatePicker`'s wheels write the selection too: fold only when the day was picked (`CalendarDay.isSameDayOfMonth`).
- **An injected dependency nothing calls is a dropped step.** "My lists" injected `navigationClient` and never removed the deleted list's screen. `/sk:review` runs `check-dependencies.py`.
- **A doc that retells a rule drifts from it.** `error-handling.md` said alerts never report a failure while `mvvm.md` and every form show `saveFailed`. A document outside `.claude/rules/` names the rule it relies on instead of restating it.
- **A stand-in value hid "not read yet".** The wish form's draft started with hryvnia until `onAppear` read the currency from the last wish or the region; nothing could tell it from a real choice, and no review caught it. The value lives in the case that has it (`type-driven-design.md` §7); `/sk:review` has it as example 11 and eval case 26.
- **Swift 6.2.4 crashes in IR generation on a main-actor method reference as a `Binding` setter.** `Binding(get: { draft.title }, set: viewModel.onTitleChange)` stopped the build with "While emitting IR SIL function … Tagged…" and no error line. Wrap it: `set: { viewModel.onTitleChange($0) }`.
- **A `NavigationLink(value:)` in a split view's sidebar did nothing.** `navigationDestination` was on the detail column's stack, so in a wide window a tap on a list was dropped with only a console line. The stack's root navigates through the router (`mvvm.md → Navigation`). Then the second list still showed the first: replacing a route in the same place of the stack keeps the screen's `@State`, so a destination takes its route as identity (`.id(route)`).
- **An unreadable reference is still a reference.** The clean-up of unused photos asked for the photo's id, got `nil` for an id it couldn't read, and would have deleted the file. A question that decides what to delete throws when it can't be answered, and the caller keeps everything.
- **A switch that converts a value lost the original.** "Every year" on and off again turned a one-time date into another year's. Whatever a control can undo is remembered until the person changes the value itself; test the way there and back.
- **A computed "today" doesn't change at midnight.** Nothing the view observes changed, so the countdown stayed on yesterday until the screen was reopened. Keep the day in stored state and update it from `.NSCalendarDayChanged`.
