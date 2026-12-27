---
lens: swiftui
rules: [design-system.md, localization.md]
app-rules: ["*-design.md"]
docs: [DESIGN_NOTES.md]
applies-to: ["**/*View.swift", "**/*Style.swift", "**/*Modifier.swift", "**/DesignSystem/**/*.swift"]
skips: ["**/Tests/**", "**/Package.swift"]
---
# Lens: SwiftUI, Design System, Localization

How screens are built and how they look and read. When the app has a design rule of its own, it is in the guide too.

## Look at

- **View**: `body` is a short outline, sub-views named `…View` by role; the view only shows state and passes on what the person does; work tied to the screen starts in `.task`.
- **Resources**: no color, font, image name, SF Symbol string or text literal on a screen — tokens, `Symbol`, generated catalog symbols; typed identifiers for geometry, scroll and focus.
- **Localization**: the `catalogs` tool has already checked the catalogs (every language, plural forms, translator comments), so don't open them; look at how the code uses the keys: no sentence built by concatenation; numbers, money and dates only through `FormatStyle`; no interpolated literal in a `LocalizedStringKey` position.
- **Layout and accessibility**: by window width, not device (wide and split screen work); Dynamic Type at every size; VoiceOver labels and traits; decorative images hidden; Reduce Motion; 44 pt hit targets; contrast in both themes.
- **Previews**: light and dark, every app language; samples built outside `#Preview` when they use another file's macro.
- **The app's design rule**: its tokens, outlines and shadows, Liquid Glass rules, tab bar, mascot — each is checkable; cite the line.

## Precedent to find

For a new component, modifier, button style or screen pattern: does `DesignSystem` or another feature already have one? Is the new screen built like its siblings (empty and error states included)? A component that exists twice is a finding.

## Not this lens

Business logic placement (structure), what happens at runtime (concurrency), test coverage (tests).
