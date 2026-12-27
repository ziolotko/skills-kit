import Dependencies
import Foundation
import KitAsync
import KitLogging
import LoggerClient
import Models
import Observation
import WishlistsClient

/// "New wish": the form opens once the lists to choose from are read.
@Observable
final class WishFormViewModel {
  enum State: Equatable {
    case loading
    case loadFailed
    case editing(wishlists: [Wishlist])
  }

  private(set) var state: State = .loading
  var draft = WishDraft(currency: .hryvnia)
  /// Bumped by «Try again»; the view restarts its load task on every change.
  private(set) var loadAttempt = Int.zero

  @ObservationIgnored
  @Dependency(\.wishlistsClient)
  private var wishlistsClient

  @ObservationIgnored
  @Dependency(\.locale)
  private var locale

  @ObservationIgnored
  @Dependency(\.logger[.wishFeature])
  private var logger

  func onAppear() async {
    guard state == .loading else { return }
    do {
      // No first value: the task was cancelled (the sheet went away). Not a failure — the next appearance loads again.
      guard let wishlists = try await wishlistsClient.wishlists().firstElement else { return }
      draft = WishDraft(
        currency: Locale.Currency.forNewWish(
          after: wishlists,
          locale: locale
        )
      )
      state = .editing(wishlists: wishlists)
    } catch {
      logger.error("Cannot load lists for the wish form: \(String(describing: error), privacy: .public)")
      state = .loadFailed
    }
  }

  func onRetryTap() {
    state = .loading
    loadAttempt += 1
  }
}
