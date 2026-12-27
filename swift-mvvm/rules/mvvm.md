---
paths:
  - "**/*.swift"
---
# MVVM and Navigation

## ViewModel

```swift
import Dependencies
import Models
import NavigationClient
import Observation
import WishlistsClient

@Observable
final class WishlistsViewModel {
  enum State: Equatable {
    case loading
    case loadFailed
    case loaded(Content)
  }

  enum Content: Equatable {
    /// No list yet.
    case empty
    case wishlists([Wishlist])
  }

  private(set) var state: State = .loading
  /// Bumped by «Try again»; the view restarts its task on every change.
  private(set) var loadAttempt = Int.zero

  @ObservationIgnored
  @Dependency(\.wishlistsClient)
  private var wishlistsClient

  @ObservationIgnored
  @Dependency(\.navigationClient)
  private var navigationClient

  @ObservationIgnored
  @Dependency(\.logger[.wishlistsFeature])
  private var logger

  func onAppear() async {
    do {
      for await wishlists in try await wishlistsClient.wishlists() {
        state = .loaded(wishlists.isEmpty ? .empty : .wishlists(wishlists))
      }
    } catch {
      logger.error("Cannot load lists: \(String(describing: error), privacy: .public)")
      state = .loadFailed
    }
  }

  func onRetryTap() {
    state = .loading
    loadAttempt += 1
  }

  func onCreateWishlistTap() {
    navigationClient.present(.newWishlist)
  }
}
```

- **`@Observable final class`**, main-actor isolated (the Features package sets `defaultIsolation(MainActor.self)`).
- **State is one enum** (see `type-driven-design.md`); `private(set)`, so only the ViewModel changes it.
- **Dependencies through `@ObservationIgnored @Dependency`**, never passed into `init` and never created inside.
- **Methods are user intents**, present tense: `onAppear()`, `onSaveTap()`, `onRetryTap()`. Async where work is async.
- **No SwiftUI in the ViewModel** except `Observation`; no `Color`, `Font`, `View`.
- **Each ViewModel is testable without its view** (see `testing.md`).
- **Everything the screen shows lives in `State`**, so a combination that can't happen can't be written either. A failed load is `.loadFailed`, with `onRetryTap()` bumping `loadAttempt`. Whatever matters in only one case is a value of that case, never a property beside `State`:
  - **An alert is part of the case it shows over**: `.editing(showsProblems: Bool, alert: Alert?)`, `.loaded(Wishlist, alert: Alert?)`. `Alert` is an enum with a case per operation (`.saveFailed`, `.confirmDeletion`, `.deleteFailed`), even when a screen has only one: they are shown one at a time, and a failed delete never says "couldn't save" (see `type-driven-design.md` §7). For the view the ViewModel derives a read-only `var alert: Alert?` from `state`; `onAlertDismiss(_:)` clears only the alert that closed.
  - **A form's field problems** appear after the first "Save" and stay: `showsProblems` is a value of `.editing`. `.saving` comes only after "Save", so it needs none.
  - **A form's draft** is a value of `.editing` and of `.saving`: `.editing(WishFormDraft, wishlists: [Wishlist], photoState: PhotoPickingState, showsProblems: Bool, alert: Alert?)`, `.saving(WishFormDraft, wishlists: [Wishlist])`. Everything entered is one value: when the domain's draft isn't all of it (the chosen list, a detail not yet a chip), the feature wraps it in its own `<Name>FormDraft`. What only editing can have, such as a photo still loading, is a value of `.editing` alone. There is no draft before the form has what it needs (the currency, the list), so nothing can read a stand-in (`type-driven-design.md` §7). The view takes the draft from its `switch`, in one `case` for `.editing` and `.saving` (two would be two views, and saving would reset the form's scroll and focus), and binds a field to an intent — `Binding(get: { draft.wish.title }, set: { viewModel.onTitleChange($0) })`, the setter a closure, never a method reference (journal in `mistakes.md`); the ViewModel changes the draft through one private `editDraft(_:)`, which does nothing outside `.editing`.
  - The view shows a confirmation the way the app's design rule says, and a failure with SwiftUI's `.alert(_:isPresented:)`, bound through the design system's `Binding(showing: .deleteFailed, of: viewModel.alert, onDismiss: viewModel.onAlertDismiss)` — never a hand-written `Binding(get:set:)` for an alert.
- **A screen that loads data has the same three cases: `.loading`, `.loadFailed`, `.loaded(Content)`.** `State` says how loading ended; a nested `enum Content` says what there is to show. "Nothing yet" is loaded too, so `.empty` is a case of `Content`, never beside `loaded`. Each case of `Content` is named after what it shows (`.wishlists`, `.form`) and carries what matters only there: its alert, its field problems.
  - **Only one thing to show → no `Content`**: `.loaded(Wishlist)`.
  - **Beside `loaded` stay** `.notFound` (the thing a screen was opened for doesn't exist) and a form's `.editing` / `.saving`.
  - The form's values exist only in `.form`, so its chosen list is never optional:

```swift
enum State: Equatable {
  case loading
  case loadFailed
  case loaded(Content)
}

enum Content: Equatable {
  /// There is no list to put a wish into yet.
  case empty
  case form(
    AddWishDraft,
    wishlists: [Wishlist],
    linkFieldProblem: LinkFieldProblem? = nil
  )
}

// The view: one flat `switch`.
switch viewModel.state {
case .loading:
  ProgressView()
case .loadFailed:
  errorView
case .loaded(.empty):
  noWishlistsView
case let .loaded(.form(draft, wishlists, _)):
  formView(
    draft,
    wishlists: wishlists
  )
}
```

  What a person entered is in the draft; what they choose from (`wishlists`) is beside it in the same case, not a property beside `State`, which would be empty before the lists are read.

## View

```swift
public struct WishlistsView: View {
  @State private var viewModel = WishlistsViewModel()

  public init() {}

  public var body: some View {
    contentView
      // A tab page: work stops while the tab is hidden. A sheet uses plain `.task`.
      .taskWhileTabActive(id: viewModel.loadAttempt) { await viewModel.onAppear() }
  }

  @ViewBuilder
  private var contentView: some View {
    switch viewModel.state {
    case .loading:
      ProgressView()
    case .loaded(.empty):
      emptyView
    case let .loaded(.wishlists(wishlists)):
      wishlistsView(wishlists)
    case .loadFailed:
      errorView
    }
  }
}
```

- **The view owns its ViewModel** in `@State private var`; a child that only reads it takes it as a plain property, a child that binds uses `@Bindable`.
- **Lifecycle work in `.task`** (cancelled automatically when the view goes away); button actions call `Task { await viewModel.onSaveTap() }`.
- **A screen inside a tab starts its work with `.taskWhileTabActive(id:)`**, not `.task`: tab pages stay alive while hidden (to keep their scroll position), so a plain `.task` would keep listening in the background. The modifier cancels the work when the tab is hidden and starts it again when it comes back — what the system `TabView` does. Sheets keep plain `.task`.
- **`body` stays a short outline.** Past ~15 lines, split into `private var xxxView: some View` / `private func xxxView(_:) -> some View`. Sub-views always end in `View` and are named by role (`searchFieldView`, not `searchFieldButton`).
- **`Props` or parameters**: a component that shows *data about something* — several fields the presentation layer builds from a domain model (a list card, a wish card, a date, an empty or error state, a photo) — takes `Props`: a `Hashable` struct (only `Equatable` when it holds `LocalizedStringResource`, which isn't `Hashable`) in an extension of the view, in `<Idea>Model.swift` next to it. A small building block with one to three values (`TextSticker(text, angle:)`, `PriceSticker(text)`) takes plain parameters. Actions (closures) are never in `Props` — they aren't `Hashable` — they come as a separate parameter. Per-state styling lives in a `Style` enum (`Chip(…, style: .accent(color))`, `.plain`) instead of loose colour parameters, so `body` stays declarative.
- **Classify every view**: *primitive* (layout only), *component* (local state, no domain types — lives in the design system), *feature view* (has a ViewModel).
- **A view becomes shared when a second screen needs it**, not before.
- **Every screen has `#Preview`s** in light and dark, Ukrainian and English; one preview may combine two of them ("light, English" and "dark, Ukrainian"). Previews resolve dependencies to `previewValue`. Text a view resolves itself takes its `@Environment(\.locale)` (see `localization.md`), so the Ukrainian preview really is Ukrainian.
- **Behaviour two screens share** (picking a photo and loading it) is a `ViewModifier` — of the feature, or of `Presentation` when two features share it — that owns its `@State` and reports through intent closures (`onPick`, `onLoadFail`): the ViewModels stay free of SwiftUI, and the work stays a task of the view. What it decides (which outcome, whether to clear the pick) is a plain type beside it with its own tests (`PhotoLoading`).
- **A sheet keeps its header** (title and close) above every state — loading, load failed, not found — so it always says what it is and can be closed.

## Navigation: one router

- **The mechanism is the `KitNavigation` brick**: a generic `Router<Route, Sheet, Step, Tab>` (`@Observable`, owns the tab, the stack, the sheet and the sheet's steps, reports each screen to analytics once) and `Navigator<Route, Sheet, Step, Tab>`, the struct of closures ViewModels call.
- **The app's routes are the navigation client's models** — `Clients/NavigationClient/Models/`: `Route`, `Sheet`, `SheetStep`, `AppTab`, one per file, each with its analytics name (`NavigationScreen`). A step inside a sheet is its own type, so it can't land on the stack, and a stack screen can't land in a sheet:

```swift
public enum Route: Hashable, Sendable {
  case wishlist(Wishlist.Id)
  case wish(Wish.Id)
}

public enum Sheet: Hashable, Sendable, Identifiable {
  case newWishlist
  case newWish(Wishlist.Id?)
  public var id: Self { self }
}

public enum SheetStep: Hashable, Sendable {
  case newWishForm(
    Wishlist.Id?,
    link: URL?
  )
}
```

- **`NavigationClient` is a thin client** in `Clients/NavigationClient/`: `typealias NavigationClient = Navigator<Route, Sheet, SheetStep, AppTab>`, `AppRouter`, `NavigationRecorder`, the `\.navigationClient` dependency (unbound until launch: calls report a bug) and `AppRouter.live(analytics:logger:)` — how this app navigates (which tab owns the stack, which routes replace the detail column), kept next to the routes it talks about.
- **`AppFeature` owns the `AppRouter`**: creates it at launch (`AppRouter.live(analytics:logger:)`), binds `navigationClient` to it (`NavigationClient(router)`) and maps every `Route` / `Sheet` to its view (`navigationDestination(for:)`, `.sheet(item:)`).
- **Plain taps navigate in the view**: `NavigationLink(value: Route.wish(wish.id))`. No ViewModel involved. **Except on the stack's root**, which a wide window shows as the split view's sidebar, outside the stack: a link there does nothing, so the tap is an intent that calls `navigationClient.push(_:)`.
- **"Back" goes through the router**: the button calls the ViewModel's `onBackTap()`, which calls `navigationClient.pop()`. Never `@Environment(\.dismiss)` for navigation — the router owns the stack, and tests see the call.
- **Navigation after an action goes through `navigationClient`** from the ViewModel: save → `navigationClient.dismissSheet()`, create → `navigationClient.push(.wishlist(id))`. Tests use `$0.navigationClient = .recording(recorder)` with a `NavigationRecorder` and assert `recorder.calls`.
- **Every navigation move lives in the router**: ViewModels call `navigationClient`'s moves and never build their own from others (a `back()` of their own that pops) — the app never extends `Router` or `AppRouter` (`architecture.md`).
- **A screen doesn't know whether it was pushed or shown as a sheet**, nor what follows it: the router and `AppFeature` do.
- **A sheet's own steps belong to the router too** (`Router.sheetPath: [SheetStep]`): a ViewModel pushes one with `navigationClient.pushStep(_:)`, and a new sheet starts with none. `AppFeature` wraps that sheet in `NavigationStack(path: $router.sheetPath)` and maps the steps with `navigationDestination(for: SheetStep.self)`.
- **A sheet's close button (× or ‹) calls `back()`**: one step back inside the sheet, or the sheet closes when it has no step left — the ViewModel needn't know which it is. Without a sheet `back()` does nothing: it never takes a screen off the stack. After a finished action (saved) it calls `dismissSheet()`.
- **After deleting**, the sheet closes and the deleted thing's screen goes with it: `dismissSheet()`, then `removeFromStack(.wishlist(id))` — it removes that screen (and those above it) only if it is on the stack, so nothing else moves. Never a blind `pop()`. A screen whose thing was deleted elsewhere shows "not found" with "Back".
- **The root model is the exception to "the view owns its ViewModel"**: the `App` struct creates `AppModel.launch()` (it binds the router once) and passes it to `AppView` with `@Bindable`.
- **Wide windows** (iPhone Duo, split screen) use `NavigationSplitView`, narrow ones `NavigationStack`, chosen by the window width, not the device. The router decides which column a route opens in.
- **Deep links** are parsed into a `Route` and handed to the router.
- **Never break the system back-swipe** with custom back buttons. A screen may hide the navigation bar for its own header: `KitNavigation` keeps the swipe working there.
