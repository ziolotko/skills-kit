import AnalyticsClient
import Dependencies
import KitAnalytics
import KitFoundation
import Models
import NavigationClient
import SettingsClient
import Testing
import WishlistsClient
@testable import WishlistsFeature

@MainActor
struct WishlistsViewModelTests {
  private let router = NavigationRecorder()
  private let analytics = AnalyticsRecorder()

  private func makeViewModel(lists: [Wishlist]) -> WishlistsViewModel {
    withDependencies {
      $0.wishlistsClient = .preview(lists)
      $0.settingsClient = .previewValue
      $0.navigationClient = .recording(router)
      $0.analytics = Analytics(destinations: [.recording(analytics)])
    } operation: {
      WishlistsViewModel()
    }
  }

  @Test
  func noWishlistsIsTheEmptyState() async throws {
    let viewModel = makeViewModel(lists: .empty)

    let appearance = Task { await viewModel.onAppear() }
    try await Task.sleep(for: .milliseconds(100))
    appearance.cancel()

    #expect(viewModel.state == .loaded(.empty))
  }

  @Test
  func navigationIntents() {
    let viewModel = makeViewModel(lists: PreviewData.wishlists)

    viewModel.onCreateWishlistTap()
    viewModel.onEditTap(PreviewData.birthday)
    viewModel.onProfileTap()

    #expect(router.calls == [
      .present(.newWishlist),
      .present(.editWishlist(PreviewData.birthday.id)),
      .select(.profile)
    ])
  }
}
