import AnalyticsClient
import Dependencies
import KitAnalytics
import KitAsync
import KitFoundation
import KitLogging
import LoggerClient
import Models
import NavigationClient
import Observation
import WishlistsClient

/// "Edit list": the title; delete from here too.
@Observable
final class WishlistFormViewModel {
  enum State: Equatable {
    case loading
    case loadFailed
    case notFound
    /// The form and what was typed. `wishCount`: the list's wishes, for the preview card. `showsProblems`: the field
    /// problems, shown from the first "Save" on.
    case editing(
      WishlistDraft,
      wishCount: Int,
      showsProblems: Bool = false,
      isConfirmingDeletion: Bool = false,
      saveFailed: Bool = false,
      deleteFailed: Bool = false
    )
    /// The same form, locked while the list is written.
    case saving(
      WishlistDraft,
      wishCount: Int
    )
  }

  let wishlistId: Wishlist.Id
  private(set) var state: State = .loading
  /// Bumped by «Try again»; the view restarts its load task on every change.
  private(set) var loadAttempt = Int.zero

  @ObservationIgnored
  @Dependency(\.wishlistsClient)
  private var wishlistsClient

  @ObservationIgnored
  @Dependency(\.navigationClient)
  private var navigationClient

  @ObservationIgnored
  @Dependency(\.analytics)
  private var analytics

  @ObservationIgnored
  @Dependency(\.logger[.wishlistsFeature])
  private var logger

  init(wishlistId: Wishlist.Id) {
    self.wishlistId = wishlistId
  }

  func onAppear() async {
    guard state == .loading else { return }
    do {
      // No first value: the task was cancelled (the sheet went away). Not a failure — the next appearance loads again.
      guard let found = try await wishlistsClient.wishlist(wishlistId).firstElement else { return }
      guard let list = found else {
        state = .notFound
        return
      }
      state = .editing(
        WishlistDraft(list),
        wishCount: list.wishes.count
      )
    } catch {
      logger.error("Cannot load list: \(String(describing: error), privacy: .public)")
      state = .loadFailed
    }
  }

  func onRetryTap() {
    state = .loading
    loadAttempt += 1
  }

  func onTitleChange(_ title: String) {
    guard case .editing(
      var draft,
      let wishCount,
      let showsProblems,
      let isConfirmingDeletion,
      let saveFailed,
      let deleteFailed
    ) = state else { return }
    draft.title = title
    state = .editing(
      draft,
      wishCount: wishCount,
      showsProblems: showsProblems,
      isConfirmingDeletion: isConfirmingDeletion,
      saveFailed: saveFailed,
      deleteFailed: deleteFailed
    )
  }

  func onSaveTap() async {
    guard case let .editing(draft, wishCount, _, _, _, _) = state else { return }
    guard let valid = draft.validated() else {
      state = .editing(
        draft,
        wishCount: wishCount,
        showsProblems: true
      )
      return
    }

    state = .saving(
      draft,
      wishCount: wishCount
    )
    do {
      try await wishlistsClient.updateWishlist(
        wishlistId,
        valid
      )
      analytics.track(.wishlistUpdated(hasDate: valid.eventDay != nil))
      navigationClient.dismissSheet()
    } catch {
      logger.error("Cannot save list: \(String(describing: error), privacy: .public)")
      state = .editing(
        draft,
        wishCount: wishCount,
        showsProblems: true,
        saveFailed: true
      )
    }
  }

  func onDeleteTap() {
    guard case let .editing(draft, wishCount, showsProblems, _, _, _) = state else { return }
    state = .editing(
      draft,
      wishCount: wishCount,
      showsProblems: showsProblems,
      isConfirmingDeletion: true
    )
  }

  func onDeleteConfirm() async {
    guard case let .editing(_, wishCount, _, _, _, _) = state else { return }
    onAlertDismiss()
    do {
      try await wishlistsClient.deleteWishlist(wishlistId)
      analytics.track(.wishlistDeleted(wishCount: wishCount))
      navigationClient.dismissSheet()
      navigationClient.removeFromStack(.wishlist(wishlistId))
    } catch {
      logger
        .error(
          "Cannot delete list \(wishlistId.rawValue, privacy: .public): \(String(describing: error), privacy: .public)"
        )
      // What was typed meanwhile stays.
      guard case let .editing(draft, _, showsProblems, _, _, _) = state else { return }
      state = .editing(
        draft,
        wishCount: wishCount,
        showsProblems: showsProblems,
        deleteFailed: true
      )
    }
  }

  func onAlertDismiss() {
    guard case let .editing(draft, wishCount, showsProblems, _, _, _) = state else { return }
    state = .editing(
      draft,
      wishCount: wishCount,
      showsProblems: showsProblems
    )
  }

  /// The sheet's ×: the router closes it, or goes one step back when it has steps.
  func onCloseTap() {
    navigationClient.back()
  }
}
