import NavigationClient

extension AppRouter {
  /// The sheet's × or ‹: one step back where the person is looking — the sheet's last step, else the sheet,
  /// else the top of the stack.
  func closeTap() {
    if sheet != nil {
      if sheetPath.isEmpty {
        sheet = nil
      } else {
        sheetPath.removeLast()
      }
      return
    }
    pop()
  }
}
