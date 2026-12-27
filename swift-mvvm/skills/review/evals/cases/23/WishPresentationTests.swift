import Foundation
import Models
import Presentation
import Testing

struct WishPresentationTests {
  @Test
  func wholePricesHaveNoKopecksAndOthersHaveTwo() throws {
    let whole = try #require(
      Money(
        amount: 450,
        currency: .hryvnia
      )
    )
    let fraction = try #require(
      Money(
        amount: Decimal(string: "12999.99") ?? .zero,
        currency: .euro
      )
    )
    let ukrainian = Locale(identifier: "uk_UA")

    // Formats put no-break spaces between groups and before the symbol: compare without spaces.
    #expect(WishPresentation.price(
      whole,
      locale: ukrainian
    ).filter { !$0.isWhitespace } == "450₴")
    #expect(WishPresentation.price(
      fraction,
      locale: ukrainian
    ).filter { !$0.isWhitespace } == "12999,99EUR")
  }
}
