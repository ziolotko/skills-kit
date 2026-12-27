import Foundation
import Models

/// How a wish reads on screen, wherever it appears.
public enum WishPresentation {
  /// "450 ₴", "€12,999.99": whole prices without kopecks, others with two.
  public static func price(_ money: Money) -> String {
    money.amount.formatted(
      .currency(code: money.currency.identifier)
        .precision(
          .fractionLength(
            money.amount.isWhole
              ? 0...0
              : 2...2
          )
        )
    )
  }
}

private extension Decimal {
  var isWhole: Bool {
    var value = self
    var rounded = Decimal()
    NSDecimalRound(
      &rounded,
      &value,
      0,
      .plain
    )
    return rounded == self
  }
}
