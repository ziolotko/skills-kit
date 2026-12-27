import Dependencies
import KitAsync
import KitFoundation
import Models
import Observation
import WishlistsClient

/// "New list": the colour starts as a suggestion — the next one after the lists the person already has.
@Observable
final class WishlistFormViewModel {
  var draft = WishlistDraft(
    title: .empty,
    eventDay: nil,
    color: .tomato
  )

  @ObservationIgnored
  @Dependency(\.wishlistsClient)
  private var wishlistsClient

  func onAppear() async {
    await suggestColor()
  }

  func onColorTap(_ color: WishlistColor) {
    draft.color = color
  }

  private func suggestColor() async {
    // A failure here only means the default colour stays; saving reports real problems.
    guard let lists = try? await wishlistsClient.wishlists().firstElement else { return }
    draft.color = WishlistColor.suggested(after: lists)
  }
}
