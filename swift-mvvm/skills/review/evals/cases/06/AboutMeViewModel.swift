import Dependencies
import Foundation
import KitAsync
import KitFoundation
import KitLogging
import LoggerClient
import Models
import NavigationClient
import Observation
import Presentation
import SettingsClient

/// "About me": the person's name (the avatar's initial) and birthday, kept on this device until sign-in (M3).
@Observable
final class AboutMeViewModel {
  enum Limits {
    /// Longer names don't fit the profile and stop being a name.
    static let maxNameLength = 40
  }

  enum State: Equatable {
    case loading
    case loadFailed
    case editing(
      AboutMeDraft,
      alert: Alert? = nil
    )
    /// The same form, locked while the settings are written.
    case saving(AboutMeDraft)
  }

  nonisolated enum Alert: Equatable, Sendable {
    case saveFailed
  }

  private(set) var state: State = .loading
  /// Bumped by «Try again»; the view restarts its load task on every change.
  private(set) var loadAttempt = Int.zero

  @ObservationIgnored
  @Dependency(\.settingsClient)
  private var settingsClient

  @ObservationIgnored
  @Dependency(\.navigationClient)
  private var navigationClient

  @ObservationIgnored
  @Dependency(\.calendar)
  private var calendar

  @ObservationIgnored
  @Dependency(\.date)
  private var date

  @ObservationIgnored
  @Dependency(\.logger[.profileFeature])
  private var logger

  var currentCalendar: Calendar { calendar }

  /// The draft on screen; `nil` before the form opens.
  var draft: AboutMeDraft? {
    switch state {
    case let .editing(draft, _),
         let .saving(draft):
      draft
    case .loadFailed,
         .loading:
      nil
    }
  }

  /// The date picker's value: the birthday, or today when there is none yet.
  var birthdayDate: Date {
    draft?.birthday.date(
      in: calendar,
      now: date.now
    ) ?? date.now
  }

  /// Birthdays are in the past.
  var latestBirthday: Date { date.now }

  var isSaving: Bool {
    guard case .saving = state else { return false }
    return true
  }

  /// The alert over the form, for the view's bindings.
  var alert: Alert? {
    guard case let .editing(_, alert) = state else { return nil }
    return alert
  }

  func onAppear() async {
    guard state == .loading else { return }
    do {
      guard let current = try await settingsClient.settings().firstElement else {
        state = .loadFailed
        return
      }
      // Another load finished first and the person may already be editing: don't overwrite it.
      guard state == .loading else { return }
      state = .editing(
        AboutMeDraft(
          name: current.name,
          birthday: DateFieldState(day: current.birthday)
        )
      )
    } catch {
      guard state == .loading else { return }
      logger.error("Cannot load settings for «About me»: \(String(describing: error), privacy: .public)")
      state = .loadFailed
    }
  }

  func onRetryTap() {
    guard state == .loadFailed else { return }
    state = .loading
    loadAttempt += 1
  }

  /// Keeps the name within ``Limits/maxNameLength``.
  func onNameChange(_ name: String) {
    editDraft { $0.name = String(name.prefix(Limits.maxNameLength)) }
  }

  func onBirthdayTap() {
    editDraft { draft in
      draft.birthday.onDayTap(
        now: date.now,
        calendar: calendar
      )
    }
  }

  func onBirthdayChange(_ newDate: Date) {
    editDraft { draft in
      draft.birthday.onDateChange(
        newDate,
        latest: latestBirthday,
        calendar: calendar
      )
    }
  }

  func onNoBirthdayTap() {
    editDraft { $0.birthday.onNoneTap() }
  }

  func onSaveTap() async {
    guard case let .editing(draft, _) = state else { return }
    state = .saving(draft)
    let name = draft.name.trimmingCharacters(in: .whitespacesAndNewlines)
    let birthday = draft.birthday.day
    do {
      try await settingsClient.update { settings in
        settings.name = name
        settings.birthday = birthday
      }
      navigationClient.dismissSheet()
    } catch {
      logger.error("Cannot save «About me»: \(String(describing: error), privacy: .public)")
      state = .editing(
        draft,
        alert: .saveFailed
      )
    }
  }

  /// Clears only the alert that closed.
  func onAlertDismiss(_ dismissed: Alert) {
    guard case let .editing(draft, alert) = state, alert == dismissed else { return }
    state = .editing(draft)
  }

  /// The sheet's ×: the router closes it, or goes one step back when it has steps.
  func onCloseTap() {
    navigationClient.back()
  }

  /// A change to the form's draft; nothing while the form isn't open for editing.
  private func editDraft(_ change: (inout AboutMeDraft) -> Void) {
    guard case .editing(var draft, let alert) = state else { return }
    change(&draft)
    state = .editing(
      draft,
      alert: alert
    )
  }
}
