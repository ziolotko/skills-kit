import DesignSystem
import Models
import Presentation
import SwiftUI

/// The top of "List": back, edit and the list's title on its colour.
struct WishlistHeaderView: View {
  private let list: Wishlist
  private let onBackTap: () -> Void
  private let onEditTap: () -> Void

  init(
    _ list: Wishlist,
    onBackTap: @escaping () -> Void,
    onEditTap: @escaping () -> Void
  ) {
    self.list = list
    self.onBackTap = onBackTap
    self.onEditTap = onEditTap
  }

  var body: some View {
    ColoredHeader(list.color.color) {
      VStack(
        alignment: .leading,
        spacing: Spacing.smallPlus
      ) {
        HStack(spacing: Spacing.xSmall) {
          Button(action: onBackTap) {
            Image(symbol: .chevronLeft)
          }
          .buttonStyle(.squareOnAccent)
          .accessibilityLabel(Text(.wishlistBack))
          Spacer(minLength: .zero)
          Button(action: onEditTap) {
            Image(symbol: .pencil)
          }
          .buttonStyle(.squareOnAccent)
        }
        Text(verbatim: list.title)
          .font(.headerTitle)
          .cappedHeadline()
          .fixedSize(
            horizontal: false,
            vertical: true
          )
          .accessibilityAddTraits(.isHeader)
      }
    }
  }
}
