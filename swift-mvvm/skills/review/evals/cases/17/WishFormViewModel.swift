import AnalyticsClient
import Dependencies
import Foundation
import KitAnalytics
import KitAsync
import KitFoundation
import KitLogging
import LoggerClient
import Models
import NavigationClient
import Observation
import WishlistsClient

/// "New wish" and "Edit wish": name, price, note, list.
@Observable
final class WishFormViewModel {
  enum State: Equatable {
    case loading
    case loadFailed
    case notFound
    /// The form. `wishlists`: the lists to choose from. `showsProblems`: the field problems, shown from the first
    /// "Save" on.
    case editing(
      WishFormDraft,
      wishlists: [Wishlist],
      showsProblems: Bool = false,
      alert: Alert? = nil
    )
    /// The same form, locked while the wish is written.
    case saving(
      WishFormDraft,
      wishlists: [Wishlist]
    )
  }

  nonisolated enum Alert: Equatable, Sendable {
    case saveFailed
  }

  let mode: WishFormMode
  private(set) var state: State = .loading
  /// Bumped by «Try again»; the view restarts its load task on every change.
  private(set) var loadAttempt = Int.zero
  private var originalWishlistId: Wishlist.Id?
  private var originalPhoto: WishPhoto?

  @ObservationIgnored
  @Dependency(\.wishlistsClient)
  private var wishlistsClient

  @ObservationIgnored
  @Dependency(\.locale)
  private var locale

  @ObservationIgnored
  @Dependency(\.navigationClient)
  private var navigationClient

  @ObservationIgnored
  @Dependency(\.analytics)
  private var analytics

  @ObservationIgnored
  @Dependency(\.logger[.wishFeature])
  private var logger

  init(mode: WishFormMode) {
    self.mode = mode
  }

  /// The draft on screen; `nil` before the form opens.
  var draft: WishFormDraft? {
    switch state {
    case let .editing(draft, _, _, _),
         let .saving(draft, _):
      draft
    case .loadFailed,
         .loading,
         .notFound:
      nil
    }
  }

  var problems: Set<WishDraft.Problem> {
    switch state {
    case let .editing(draft, _, true, _),
         let .saving(draft, _):
      draft.wish.problems
    case .editing,
         .loadFailed,
         .loading,
         .notFound:
      .empty
    }
  }

  var isSaving: Bool {
    guard case .saving = state else { return false }
    return true
  }

  /// The alert over the form, for the view's bindings.
  var alert: Alert? {
    guard case let .editing(_, _, _, alert) = state else { return nil }
    return alert
  }

  func onAppear() async {
    guard state == .loading else { return }
    let wishlists: [Wishlist]
    do {
      guard let loaded = try await wishlistsClient.wishlists().firstElement else {
        // No first value: the task was cancelled (the sheet went away). Not a failure — the next appearance loads
        // again.
        return
      }
      wishlists = loaded
    } catch {
      logger.error("Cannot load lists for the wish form: \(String(describing: error), privacy: .public)")
      state = .loadFailed
      return
    }
    // The previous wish's currency; before the first one, the region's. The form can change it.
    let currency = Locale.Currency.forNewWish(
      after: wishlists,
      locale: locale
    )

    switch mode {
    case let .create(preselected, link):
      startNewWish(
        WishDraft(
          currency: currency,
          linkText: link?.absoluteString ?? .empty
        ),
        in: wishlists,
        preferring: preselected
      )
    case let .edit(wishId):
      guard let list = wishlists.first(where: { $0.wishes.contains { $0.id == wishId } }),
            let wish = list.wishes.first(where: { $0.id == wishId })
      else {
        state = .notFound
        return
      }
      originalWishlistId = list.id
      originalPhoto = wish.photo
      state = .editing(
        WishFormDraft(
          wish: WishDraft(
            wish,
            defaultCurrency: currency
          ),
          wishlistId: list.id
        ),
        wishlists: wishlists
      )
    }
  }

  func onRetryTap() {
    state = .loading
    loadAttempt += 1
  }

  /// "New wish" opens the form only once it has found lists.
  private func startNewWish(
    _ wish: WishDraft,
    in wishlists: [Wishlist],
    preferring preselected: Wishlist.Id?
  ) {
    guard let wishlistId = wishlists.idForNewWish(preferring: preselected) else {
      logger.fault("The wish form opened for a new wish without any list")
      assertionFailure("The wish form opened for a new wish without any list")
      state = .loadFailed
      return
    }
    state = .editing(
      WishFormDraft(
        wish: wish,
        wishlistId: wishlistId
      ),
      wishlists: wishlists
    )
  }

  func onTitleChange(_ title: String) {
    editDraft { $0.wish.title = title }
  }

  func onLinkTextChange(_ linkText: String) {
    editDraft { $0.wish.linkText = linkText }
  }

  func onNoteChange(_ note: String) {
    editDraft { $0.wish.note = note }
  }

  func onAmountChange(_ amount: Decimal?) {
    editDraft { $0.wish.amount = amount }
  }

  func onCurrencyChange(_ currency: Locale.Currency) {
    editDraft { $0.wish.currency = currency }
  }

  func onWishlistPick(_ wishlistId: Wishlist.Id) {
    editDraft { $0.wishlistId = wishlistId }
  }

  func onSaveTap() async {
    guard case let .editing(draft, wishlists, _, _) = state else { return }
    guard let valid = draft.wish.validated() else {
      state = .editing(
        draft,
        wishlists: wishlists,
        showsProblems: true
      )
      return
    }

    state = .saving(
      draft,
      wishlists: wishlists
    )
    do {
      switch mode {
      case .create:
        let wish = try await wishlistsClient.addWish(
          valid,
          draft.wishlistId
        )
        logger.notice("Added wish '\(valid.title, privacy: .public)' as \(wish.id.rawValue, privacy: .public)")
        analytics.track(
          .wishCreated(
            hasPhoto: valid.photo != nil,
            hasPrice: valid.price != nil,
            hasLink: valid.link != nil
          )
        )
      case let .edit(wishId):
        try await wishlistsClient.updateWish(
          wishId,
          valid,
          draft.wishlistId
        )
        analytics.track(.wishUpdated(movedToAnotherWishlist: draft.wishlistId != originalWishlistId))
        if valid.photo?.local != nil, valid.photo != originalPhoto {
          analytics.track(.wishPhotoAdded)
        }
      }
      navigationClient.dismissSheet()
    } catch {
      logger.error("Cannot save wish: \(String(describing: error), privacy: .public)")
      state = .editing(
        draft,
        wishlists: wishlists,
        showsProblems: true,
        alert: .saveFailed
      )
    }
  }

  /// Clears only the alert that closed: a newer one may already have replaced it.
  func onAlertDismiss(_ dismissed: Alert) {
    guard case let .editing(draft, wishlists, showsProblems, alert) = state,
          alert == dismissed else { return }
    state = .editing(
      draft,
      wishlists: wishlists,
      showsProblems: showsProblems
    )
  }

  /// One step back: to the link step of "New wish", or out of "Edit wish" — the router knows which.
  func onCloseTap() {
    navigationClient.back()
  }

  /// A change to the form's draft; nothing while the form isn't open for editing.
  private func editDraft(_ change: (inout WishFormDraft) -> Void) {
    guard case .editing(var draft, let wishlists, let showsProblems, let alert) = state else { return }
    change(&draft)
    state = .editing(
      draft,
      wishlists: wishlists,
      showsProblems: showsProblems,
      alert: alert
    )
  }
}
