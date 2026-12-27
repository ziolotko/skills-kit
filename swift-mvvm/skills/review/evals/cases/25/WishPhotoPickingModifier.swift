import PhotosUI
import SwiftUI

/// The photo library and loading the picked photo. The load is a task of the view: it stops when the
/// screen closes, and a newer pick replaces one still loading.
struct WishPhotoPickingModifier: ViewModifier {
  @Binding private var isPresented: Bool
  private let onLoadStart: () -> Void
  private let onPick: (Data) async -> Void
  private let onLoadFail: () -> Void

  @State private var pickedItem: PhotosPickerItem?

  init(
    isPresented: Binding<Bool>,
    onLoadStart: @escaping () -> Void,
    onPick: @escaping (Data) async -> Void,
    onLoadFail: @escaping () -> Void
  ) {
    _isPresented = isPresented
    self.onLoadStart = onLoadStart
    self.onPick = onPick
    self.onLoadFail = onLoadFail
  }

  func body(content: Content) -> some View {
    content
      .photosPicker(
        isPresented: $isPresented,
        selection: $pickedItem,
        matching: .images,
        photoLibrary: .shared()
      )
      .task(id: pickedItem) {
        guard let item = pickedItem else { return }
        await load(item)
      }
  }

  private func load(_ item: PhotosPickerItem) async {
    onLoadStart()
    switch await WishPhotoLoading.outcome(of: { try await item.loadTransferable(type: Data.self) }) {
    case let .loaded(data):
      await onPick(data)
      finish(item)
    case .unreadable:
      finish(item)
      onLoadFail()
    case .cancelled:
      // The newer pick owns `pickedItem` now.
      break
    }
  }

  private func finish(_ item: PhotosPickerItem) {
    guard WishPhotoLoading.clearsPick(
      item,
      current: pickedItem,
      isCancelled: Task.isCancelled
    ) else { return }
    pickedItem = nil
  }
}

extension View {
  func wishPhotoPicking(
    isPresented: Binding<Bool>,
    onLoadStart: @escaping () -> Void,
    onPick: @escaping (Data) async -> Void,
    onLoadFail: @escaping () -> Void
  ) -> some View {
    modifier(
      WishPhotoPickingModifier(
        isPresented: isPresented,
        onLoadStart: onLoadStart,
        onPick: onPick,
        onLoadFail: onLoadFail
      )
    )
  }
}
