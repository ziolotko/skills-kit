---
lens: concurrency
rules: [clients.md]
applies-to: ["**/*ViewModel.swift", "**/Clients/**/*.swift"]
skips: ["**/Tests/**"]
---
# Concurrency, in an MVVM app

## Look at: ViewModels and clients

- **Isolation**: features and the design system main-actor by default; Domain and KIT off main; client closures `@Sendable`, never `@MainActor`.
- **ViewModels**: no `Task {}` unless the handle is stored and cancelled; streams iterated inside the method `.task` calls; a copy read before an `await` is never written back.
- **Clients**: each has its own error enum and never exposes a brick's error; a change that can fail is one atomic operation.
- **Analytics**: screens are reported by the router only.
