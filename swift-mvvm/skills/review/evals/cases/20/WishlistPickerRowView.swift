import DesignSystem
import Models
import SwiftUI
import WishlistsFeature

/// "Add to" / "List": a white row with the chosen list as a coloured chip that opens a menu.
struct WishlistPickerRow: View {
  private let label: LocalizedStringResource
  private let wishlists: [Wishlist]
  @Binding private var wishlistId: Wishlist.Id

  init(
    _ label: LocalizedStringResource,
    wishlists: [Wishlist],
    wishlistId: Binding<Wishlist.Id>
  ) {
    self.label = label
    self.wishlists = wishlists
    _wishlistId = wishlistId
  }

  var body: some View {
    HStack {
      Text(label)
        .font(.detail)
        .foregroundStyle(Palette.secondaryText)
      Spacer(minLength: Spacing.small)
      Menu {
        Picker(selection: $wishlistId) {
          ForEach(wishlists) { list in
            Text(verbatim: list.title)
              .tag(list.id)
          }
        } label: {
          Text(label)
        }
        .pickerStyle(.inline)
      } label: {
        if let list = wishlists.first(where: { $0.id == wishlistId }) {
          // The same chip "My lists" shows on its cards.
          WishlistChip(
            list,
            trailingSymbol: .chevronDown
          )
          .frame(minHeight: HitTarget.minimum)
          .contentShape(.rect)
        }
      }
      .accessibilityLabel(Text(label))
      .accessibilityValue(Text(verbatim: wishlists.first { $0.id == wishlistId }?.title ?? .empty))
    }
    .padding(
      .horizontal,
      Spacing.smallPlus
    )
    .padding(
      .vertical,
      Spacing.xxSmall
    )
    .background(
      RoundedRectangle(cornerRadius: Radius.row)
        .fill(Palette.surface)
    )
    .overlay(
      RoundedRectangle(cornerRadius: Radius.row)
        .strokeBorder(
          Palette.ink,
          lineWidth: Outline.regular
        )
    )
  }
}
