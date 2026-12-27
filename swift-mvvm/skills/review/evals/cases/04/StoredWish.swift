import Foundation
import Models

/// A wish in the lists file. A value this version can't read (a price written by a newer version) stays
/// in the file: nothing the person entered is lost.
struct StoredWish: Codable, Sendable, Hashable {
  let id: UUID
  var title: String
  var price: StoredMoney?
  var note: String
  let createdAt: Date
}

extension Wish {
  init(_ stored: StoredWish) {
    self.init(
      id: Id(stored.id),
      title: stored.title,
      price: stored.price.flatMap(Money.init),
      note: stored.note,
      createdAt: stored.createdAt
    )
  }
}

extension StoredWish {
  /// Saves the form's edit.
  mutating func apply(_ wish: WishDraft.Valid) {
    title = wish.title
    price = wish.price.map(StoredMoney.init)
    note = wish.note
  }
}
