import Dependencies
import KitLogging
import LoggerClient
import Models
import Observation
import SettingsClient

/// "Profile": the analytics switch gives or withdraws consent.
@Observable
final class ProfileViewModel {
  enum State: Equatable {
    case loading
    case loadFailed
    case loaded(
      AppSettings,
      alert: Alert? = nil
    )
  }

  nonisolated enum Alert: Equatable, Sendable {
    case saveFailed
  }

  private(set) var state: State = .loading
  private(set) var loadAttempt = Int.zero

  @ObservationIgnored
  @Dependency(\.settingsClient)
  private var settingsClient

  @ObservationIgnored
  @Dependency(\.logger[.profileFeature])
  private var logger

  func onAppear() async {
    do {
      for await settings in try await settingsClient.settings() {
        // New settings don't close an alert that is open.
        state = .loaded(
          settings,
          alert: alert
        )
      }
    } catch {
      logger.error("Cannot load settings: \(String(describing: error), privacy: .public)")
      state = .loadFailed
    }
  }

  func onRetryTap() {
    state = .loading
    loadAttempt += 1
  }

  func onAnalyticsToggle(_ isEnabled: Bool) async {
    let consent: AnalyticsConsent = isEnabled
      ? .granted
      : .denied
    guard case let .loaded(current, _) = state, current.analyticsConsent != consent else { return }
    do {
      try await settingsClient.update { $0.analyticsConsent = consent }
    } catch {
      logger.error("Cannot save analytics consent: \(String(describing: error), privacy: .public)")
      guard case let .loaded(settings, _) = state else { return }
      state = .loaded(
        settings,
        alert: .saveFailed
      )
    }
  }

  /// The alert over the profile, for the view's bindings.
  var alert: Alert? {
    guard case let .loaded(_, alert) = state else { return nil }
    return alert
  }

  /// Clears only the alert that closed.
  func onAlertDismiss(_ dismissed: Alert) {
    guard case let .loaded(settings, alert) = state, alert == dismissed else { return }
    state = .loaded(settings)
  }
}
