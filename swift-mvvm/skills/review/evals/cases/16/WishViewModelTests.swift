import AnalyticsClient
import Dependencies
import Foundation
import KitAnalytics
import KitAsync
import KitFoundation
import Models
import NavigationClient
import Testing
@testable import WishFeature
import WishlistsClient
import WishPhotosClient

@MainActor
struct WishViewModelTests {
  private let router = NavigationRecorder()
  private let analytics = AnalyticsRecorder()

  @Test
  func deletingAWishLeavesItsScreen() async throws {
    let wish = try #require(PreviewData.birthday.wishes.first)
    let client = withDependencies {
      $0.uuid = .incrementing
      $0.date.now = Date(timeIntervalSince1970: 1_800_000_000)
    } operation: {
      WishlistsClient.preview(PreviewData.wishlists)
    }
    let viewModel = withDependencies {
      $0.wishlistsClient = client
      $0.wishPhotosClient = .previewValue
      $0.navigationClient = .recording(router)
      $0.analytics = Analytics(destinations: [.recording(analytics)])
    } operation: {
      WishViewModel(wishId: wish.id)
    }

    viewModel.onDeleteTap()
    #expect(viewModel.alert == .confirmDeletion)
    await viewModel.onDeleteConfirm()

    #expect(viewModel.alert == nil)
    #expect(router.calls == [.removeFromStack(.wish(wish.id))])
    #expect(analytics.events == [.wishDeleted])
    let lists = try await client.wishlists().firstElement ?? .empty
    #expect(!lists.contains { $0.wishes.contains { $0.id == wish.id } })
  }

  @Test
  func aFailedDeleteSaysSoAndStays() async throws {
    let wish = try #require(PreviewData.birthday.wishes.first)
    let viewModel = withDependencies {
      $0.wishlistsClient = .preview(PreviewData.wishlists)
      $0.wishlistsClient.deleteWish = { _ throws(WishlistsError) in throw .unwritable }
      $0.wishPhotosClient = .previewValue
      $0.navigationClient = .recording(router)
      $0.analytics = Analytics(destinations: [.recording(analytics)])
    } operation: {
      WishViewModel(wishId: wish.id)
    }

    await viewModel.onDeleteConfirm()

    #expect(viewModel.alert == .deleteFailed)
    #expect(router.calls.isEmpty)
    #expect(analytics.events.isEmpty)
    viewModel.onAlertDismiss(.deleteFailed)
    #expect(viewModel.alert == nil)
  }
}
