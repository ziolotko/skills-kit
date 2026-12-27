import Dependencies
import KitTestSupport
import Models
@testable import ProfileFeature
import SettingsClient
import Testing
import WishlistsClient

@MainActor
struct ProfileViewModelTests {
  @Test
  func unreadableListsShowNoStatsRatherThanZeros() async {
    let viewModel = withDependencies {
      $0.settingsClient = .previewValue
      $0.wishlistsClient.wishlists = { () throws(WishlistsError) in throw .unreadable }
    } operation: {
      ProfileViewModel()
    }

    await whileAppeared(viewModel.onAppear) {
      #expect(await waitUntil { viewModel.state == .loaded(.newInstall) })
    }
    #expect(viewModel.stats == nil)
  }
}
