---
lens: tests
rules: [testing.md]
applies-to: ["**/*ViewModel.swift", "**/LiveValue.swift"]
---
# Tests, in an MVVM app

## Look at: ViewModels and clients

- **Coverage**: every state transition and every navigation call of a ViewModel. A ViewModel or a client's live mapping in scope without tests for its decisions is a `should`.
- **Shape**: `@MainActor struct` for ViewModels, created inside `withDependencies`; what the test doesn't stub stays `unimplemented`.
- **Helpers**: `KitTestSupport`, and recorders like `NavigationRecorder` and `LogRecorder`.
