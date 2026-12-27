import DesignSystem
import KitFoundation
import SwiftUI

/// The line under the consent question: what analytics never include, its start in bold.
struct ConsentNoteView: View {
  var body: some View {
    (Text(.consentNeverTitle).bold() + Text(verbatim: .space) + Text(.consentNeverMessage))
      .font(.captionText)
      .foregroundStyle(Palette.bodySecondary)
      .fixedSize(
        horizontal: false,
        vertical: true
      )
  }
}
