---
lens: swiftui
rules: [mvvm.md]
applies-to: ["**/*ViewModel.swift", "**/*Model.swift", "**/Presentation/**/*.swift", "**/AppFeature/**/*.swift", "**/NavigationClient/**/*.swift"]
skips: ["**/Tests/**"]
---
# SwiftUI, in an MVVM app

## Look at: screens

- **ViewModel**: `@Observable final class`, one `State` enum `private(set)`, dependencies only through `@ObservationIgnored @Dependency`, intents in the present tense, no SwiftUI types except `Observation`, no `Task {}` unless stored and cancelled.
- **View**: owns its ViewModel in `@State private var`; `body` a short outline, sub-views named `…View` by role; `switch` over the state, never branches on optionals; lifecycle work in `.task`, and in `.taskWhileTabActive(id:)` inside a tab.
- **Props or parameters**: data about something → `Props` (`Hashable`, or `Equatable` with `LocalizedStringResource`), plain values, no Domain types in components, no closures in `Props`; per-state styling through a `Style` enum.
- **Navigation**: plain taps through `NavigationLink(value:)`; after an action through `navigationClient`; views never know how they're presented; the back-swipe keeps working.

## Precedent to find: screens

The shape of the state enum, `contentView`, and how sibling ViewModels load, retry and report a failure.
