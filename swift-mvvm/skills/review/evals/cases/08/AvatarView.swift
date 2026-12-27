import DesignSystem
import SwiftUI

/// The person's initial on a tilted yellow tile, with a pencil badge: opens "About me".
struct AvatarView: View {
  let initial: String

  var body: some View {
    Text(verbatim: initial)
      .font(.avatarInitial)
      .foregroundStyle(Palette.inkOnAccent)
      .frame(
        width: 112,
        height: 112
      )
      .outlinedCard(
        fill: Palette.sun,
        cornerRadius: Radius.group
      )
      .rotationEffect(.degrees(-4))
      .overlay(alignment: .bottomTrailing) {
        Image(symbol: .pencil)
          .font(.symbolSmall)
          .foregroundStyle(Palette.inkOnAccent)
          .frame(
            width: 40,
            height: 40
          )
          .background(Circle().fill(Palette.sticker))
          .overlay(
            Circle().strokeBorder(
              Palette.inkOnAccent,
              lineWidth: Outline.regular
            )
          )
          .offset(
            x: 8,
            y: 4
          )
      }
      .accessibilityHidden(true)
  }
}
