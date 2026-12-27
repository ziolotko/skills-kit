import AnalyticsClient
import Dependencies
import KitAnalytics
import KitLogging
import LoggerClient
import Models
import NavigationClient
import Observation
import WishlistsClient

/// "My lists": the person's lists, newest first. Deleting one asks first.
@Observable
final class WishlistsViewModel {
  enum State: Equatable {
    case loading
    case loadFailed
    case loaded(Content)
  }

  /// What the lists that were read lead to.
  enum Content: Equatable {
    /// No list yet.
    case empty
    case wishlists(
      [Wishlist],
      alert: Alert? = nil
    )
  }

  /// The screen shows one alert at a time.
  nonisolated enum Alert: Equatable, Sendable {
    case confirmDeletion(Wishlist)
    case deleteFailed
  }

  private(set) var state: State = .loading
  /// Bumped by «Try again» — the view's `.task(id:)` restarts loading.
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

  func onAppear() async {
    do {
      for await lists in try await wishlistsClient.wishlists() {
        // A change to the lists doesn't close an alert that is open.
        let content: Content = lists.isEmpty
          ? .empty
          : .wishlists(
            lists,
            alert: alert
          )
        state = .loaded(content)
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

  func onProfileTap() {
    navigationClient.select(.profile)
  }

  func onEditTap(_ list: Wishlist) {
    navigationClient.present(.editWishlist(list.id))
  }

  /// The list the confirmation asks about, while it is shown.
  var wishlistToDelete: Wishlist? {
    guard case let .confirmDeletion(list) = alert else { return nil }
    return list
  }

  func onDeleteTap(_ list: Wishlist) {
    show(.confirmDeletion(list))
  }

  /// Takes the list itself: the alert clears ``alert`` as it closes, before the confirmation's task runs.
  func onDeleteConfirm(_ list: Wishlist) async {
    onAlertDismiss(.confirmDeletion(list))
    do {
      try await wishlistsClient.deleteWishlist(list.id)
      analytics.track(.wishlistDeleted(wishCount: list.wishes.count))
      // A wide window may show this list in the detail column.
      navigationClient.removeFromStack(.wishlist(list.id))
    } catch {
      logger
        .error(
          "Cannot delete list \(list.id.rawValue, privacy: .public): \(String(describing: error), privacy: .public)"
        )
      show(.deleteFailed)
    }
  }

  /// The alert over the lists, for the view's bindings.
  var alert: Alert? {
    guard case let .loaded(.wishlists(_, alert)) = state else { return nil }
    return alert
  }

  /// Clears only the alert that closed: a newer one may already have replaced it.
  func onAlertDismiss(_ dismissed: Alert) {
    guard case let .loaded(.wishlists(lists, alert)) = state, alert == dismissed else { return }
    state = .loaded(.wishlists(lists))
  }

  /// Over the lists only: there is nothing to ask about or report while they load.
  private func show(_ alert: Alert) {
    guard case let .loaded(.wishlists(lists, _)) = state else { return }
    state = .loaded(
      .wishlists(
        lists,
        alert: alert
      )
    )
  }
}
