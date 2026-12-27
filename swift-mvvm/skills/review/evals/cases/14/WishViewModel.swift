import AnalyticsClient
import Dependencies
import Foundation
import KitAnalytics
import KitLogging
import LoggerClient
import Models
import NavigationClient
import Observation
import WishlistsClient
import WishPhotosClient

/// "My wish": one wish with its photo, price, link and note.
@Observable
final class WishViewModel {
  enum State: Equatable {
    case loading
    case loadFailed
    case loaded(
      WishInWishlist,
      photoState: WishPhotoState = .idle,
      alert: Alert? = nil
    )
    case notFound
  }

  /// The screen shows one alert at a time.
  nonisolated enum Alert: Equatable, Sendable {
    case confirmDeletion
    case deleteFailed
  }

  let wishId: Wish.Id
  private(set) var state: State = .loading
  private(set) var loadAttempt = Int.zero
  /// While this screen deletes its wish, the stream's `nil` is that deletion: the screen keeps the
  /// wish as it slides away instead of saying it was deleted.
  @ObservationIgnored
  private var isDeletingWish = false

  @ObservationIgnored
  @Dependency(\.wishlistsClient)
  private var wishlistsClient

  @ObservationIgnored
  @Dependency(\.wishPhotosClient)
  private var wishPhotosClient

  @ObservationIgnored
  @Dependency(\.navigationClient)
  private var navigationClient

  @ObservationIgnored
  @Dependency(\.analytics)
  private var analytics

  @ObservationIgnored
  @Dependency(\.logger[.wishFeature])
  private var logger

  init(wishId: Wish.Id) {
    self.wishId = wishId
  }

  func photoURL(_ photo: WishLocalPhoto) -> URL {
    wishPhotosClient.url(photo.id)
  }

  func onAppear() async {
    do {
      for await item in try await wishlistsClient.wish(wishId) {
        if let item {
          // A change to the wish doesn't close an alert that is open, nor end the wait for a photo.
          state = .loaded(
            item,
            photoState: photoState,
            alert: alert
          )
        } else if !isDeletingWish {
          state = .notFound
        }
      }
    } catch {
      logger
        .error("Cannot load wish \(wishId.rawValue, privacy: .public): \(String(describing: error), privacy: .public)")
      state = .loadFailed
    }
  }

  func onRetryTap() {
    state = .loading
    loadAttempt += 1
  }

  func onBackTap() {
    navigationClient.pop()
  }

  /// Where the photo picked for this wish is.
  var photoState: WishPhotoState {
    guard case let .loaded(_, photoState, _) = state else { return .idle }
    return photoState
  }

  func onEditTap() {
    navigationClient.present(.editWish(wishId))
  }

  func onDeleteTap() {
    show(.confirmDeletion)
  }

  func onDeleteConfirm() async {
    onAlertDismiss(.confirmDeletion)
    isDeletingWish = true
    do {
      try await wishlistsClient.deleteWish(wishId)
      analytics.track(.wishDeleted)
      navigationClient.removeFromStack(.wish(wishId))
    } catch {
      logger
        .error(
          "Cannot delete wish \(wishId.rawValue, privacy: .public): \(String(describing: error), privacy: .public)"
        )
      isDeletingWish = false
      show(.deleteFailed)
    }
  }

  /// The alert over the wish, for the view's bindings.
  var alert: Alert? {
    guard case let .loaded(_, _, alert) = state else { return nil }
    return alert
  }

  /// Clears only the alert that closed: a newer one may already have replaced it.
  func onAlertDismiss(_ dismissed: Alert) {
    guard case let .loaded(item, photoState, alert) = state, alert == dismissed else { return }
    state = .loaded(
      item,
      photoState: photoState
    )
  }

  /// Over the wish only: there is nothing to ask about or report while it loads.
  private func show(_ alert: Alert) {
    guard case let .loaded(item, photoState, _) = state else { return }
    state = .loaded(
      item,
      photoState: photoState,
      alert: alert
    )
  }

  /// Over the wish only, like ``show(_:)``.
  private func showPhotoState(_ photoState: WishPhotoState) {
    guard case let .loaded(item, _, alert) = state else { return }
    state = .loaded(
      item,
      photoState: photoState,
      alert: alert
    )
  }

  func onPhotoLoadStart() {
    showPhotoState(.processing)
  }

  /// "Add photo" on a wish without one: saves the picked photo and sets it on the wish —
  /// only the photo, so an edit saved meanwhile is never undone.
  func onPhotoPick(_ data: Data) async {
    guard case .loaded = state else { return }
    showPhotoState(.processing)
    do {
      let photo = try await wishPhotosClient.save(data)
      try await wishlistsClient.setWishPhoto(
        wishId,
        .local(photo)
      )
      analytics.track(.wishPhotoAdded)
      showPhotoState(.idle)
    } catch {
      logger.error("Cannot add a photo to the wish: \(String(describing: error), privacy: .public)")
      showPhotoState(.failed)
    }
  }

  func onPhotoLoadFail() {
    showPhotoState(.failed)
  }

  func onOpenInStoreTap() {
    analytics.track(.wishStoreOpened)
  }
}
