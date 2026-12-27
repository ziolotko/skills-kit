import Dependencies
import Foundation
import KitFoundation
import KitLogging
import LoggerClient
import Models
import NavigationClient
import Observation
import WishlistsClient

/// "New wish", the first step: a link to the product (or "Fill in by hand") and the list.
/// "Next" reads the link's page ("Recognizing", a step of this sheet); "Fill in manually" opens the empty form.
@Observable
final class AddWishViewModel {
  enum State: Equatable {
    case loading
    case loadFailed
    /// There is no list to put a wish into yet.
    case empty
    /// `wishlists`: the lists to choose from. `linkFieldProblem`: why the link field says it needs a link; `nil`
    /// while it says nothing.
    case form(
      AddWishDraft,
      wishlists: [Wishlist],
      linkFieldProblem: LinkFieldProblem? = nil
    )
  }

  enum LinkFieldProblem: Equatable {
    /// "Next" found no link: shown while the field holds none.
    case linkMissing
    /// The last paste held no link: shown even over a valid link, until the text changes — a paste must never fail
    /// silently.
    case pasteIsNotALink
  }

  private(set) var state: State = .loading
  /// Bumped by «Try again»; the view restarts its load task on every change.
  private(set) var loadAttempt = Int.zero

  private let preselectedWishlistId: Wishlist.Id?

  @ObservationIgnored
  @Dependency(\.wishlistsClient)
  private var wishlistsClient

  @ObservationIgnored
  @Dependency(\.navigationClient)
  private var navigationClient

  @ObservationIgnored
  @Dependency(\.logger[.wishFeature])
  private var logger

  init(wishlistId: Wishlist.Id?) {
    preselectedWishlistId = wishlistId
  }

  /// What was entered, while the form is on screen.
  var draft: AddWishDraft? {
    guard case let .form(draft, _, _) = state else { return nil }
    return draft
  }

  var hasLinkFieldProblem: Bool {
    guard case let .form(draft, _, linkFieldProblem) = state else { return false }
    switch linkFieldProblem {
    case .none:
      return false
    case .linkMissing:
      return draft.link == nil
    case .pasteIsNotALink:
      return true
    }
  }

  /// Reads the lists. While there is none, it keeps listening: the one made with "Create a list" arrives,
  /// and the wish goes into it. A cancelled task ends the stream with nothing to show: not a failure.
  func onAppear() async {
    guard state == .loading || state == .empty else { return }
    do {
      for await loaded in try await wishlistsClient.wishlists() {
        guard let wishlistId = loaded.idForNewWish(preferring: preselectedWishlistId) else {
          state = .empty
          continue
        }
        state = .form(
          AddWishDraft(wishlistId: wishlistId),
          wishlists: loaded
        )
        return
      }
    } catch {
      logger.error("Cannot load lists for a new wish: \(String(describing: error), privacy: .public)")
      state = .loadFailed
    }
  }

  func onRetryTap() {
    state = .loading
    loadAttempt += 1
  }

  /// A change of the text ends a failed paste's problem; the field keeps saying it needs a link while it holds none.
  func onLinkTextChange(_ text: String) {
    guard case .form(var draft, let wishlists, let linkFieldProblem) = state,
          draft.linkText != text else { return }
    draft.linkText = text
    state = .form(
      draft,
      wishlists: wishlists,
      linkFieldProblem: linkFieldProblem == .pasteIsNotALink ? .linkMissing : linkFieldProblem
    )
  }

  func onWishlistPick(_ wishlistId: Wishlist.Id) {
    guard case .form(var draft, let wishlists, let linkFieldProblem) = state else { return }
    draft.wishlistId = wishlistId
    state = .form(
      draft,
      wishlists: wishlists,
      linkFieldProblem: linkFieldProblem
    )
  }

  /// "Paste": what the clipboard held, if anything. Only a link fills the field; anything
  /// else shows the field's problem.
  func onPaste(_ text: String?) {
    guard let text, let link = WishDraft.link(from: text) else {
      showLinkFieldProblem(.pasteIsNotALink)
      return
    }
    replaceLinkText(link.absoluteString)
  }

  func onClearLinkTap() {
    replaceLinkText(.empty)
  }

  /// "Next": recognition of the link, or the field's problem when there is nothing usable.
  func onNextTap() {
    guard case let .form(draft, _, linkFieldProblem) = state else { return }
    guard let link = draft.link else {
      // A failed paste keeps saying so: it is the newer, more precise reason.
      if linkFieldProblem == nil {
        showLinkFieldProblem(.linkMissing)
      }
      return
    }
    navigationClient.pushStep(
      .wishRecognition(
        draft.wishlistId,
        link: link
      )
    )
  }

  func onManualTap() {
    guard let draft else { return }
    navigationClient.pushStep(
      .newWishForm(
        draft.wishlistId,
        link: nil
      )
    )
  }

  /// The list form as a step of this sheet: saving comes back here, into the new list.
  func onCreateWishlistTap() {
    navigationClient.pushStep(.newWishlistForm)
  }

  /// The sheet's ×: the router closes it, or goes one step back when it has steps.
  func onCloseTap() {
    navigationClient.back()
  }

  /// A new link, or none: whatever the field said about the old one is over.
  private func replaceLinkText(_ text: String) {
    guard case .form(var draft, let wishlists, _) = state else { return }
    draft.linkText = text
    state = .form(
      draft,
      wishlists: wishlists
    )
  }

  private func showLinkFieldProblem(_ problem: LinkFieldProblem) {
    guard case let .form(draft, wishlists, _) = state else { return }
    state = .form(
      draft,
      wishlists: wishlists,
      linkFieldProblem: problem
    )
  }
}
