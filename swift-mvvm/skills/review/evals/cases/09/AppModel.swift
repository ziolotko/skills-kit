import AnalyticsClient
import Dependencies
import KitAnalytics
import KitLogging
import LoggerClient
import Models
import Observation
import SettingsClient

/// The app's root: keeps analytics on or off as the saved consent says.
@Observable
final class AppModel {
  @ObservationIgnored
  @Dependency(\.settingsClient)
  private var settingsClient

  @ObservationIgnored
  @Dependency(\.analytics)
  private var analytics

  @ObservationIgnored
  @Dependency(\.logger[.appFeature])
  private var logger

  func onAppear() async {
    await followSettings()
  }

  /// The settings client logs why the file can't be read; nothing on screen depends on this failure.
  private func followSettings() async {
    do {
      for await settings in try await settingsClient.settings() {
        analytics.setEnabled(settings.isAnalyticsEnabled)
      }
    } catch {
      logger.error("Cannot read settings: \(String(describing: error), privacy: .public)")
    }
  }
}
