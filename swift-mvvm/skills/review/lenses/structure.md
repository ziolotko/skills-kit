---
lens: structure
rules: [architecture.md, clients.md]
docs: [CLAUDE.md, ARCHITECTURE.md, DECISIONS.md, PLAN.md]
applies-to: ["**/*.swift"]
skips: ["**/Tests/**"]
---
# Structure, in an MVVM app

Judge what the `imports` tool found: an import in a forbidden direction is a finding even when it is declared.

## Look at: modules

- **Dependency direction**: `App → Features → Presentation → Domain → KIT` (and `DesignSystem` beside `Presentation`). Every `import` and every `Package.swift` dependency points inward; no cycle; features never import each other; the design system knows no Domain type; a KIT brick never imports an app module or a DI library.
- **Manifest shape**: `Package(...)` first; then the targets enum and its builder; then `enum Module` — the same in every package (`architecture.md`). A string dependency, a hand-written test target next to a builder, or a manifest that drifted from its siblings is a finding.
- **The narrowest home**: a domain type in `Models`; a side effect in its own client target; how a domain value looks on screen, shared by features, in `Presentation`; a component in `DesignSystem`; app-agnostic infrastructure in a KIT brick; something one feature uses stays in that feature. No "Utils", "Common", "Shared", "Helpers".
- **Clients**: the three files on top, models in `Models/` one type per file, storage types in `Storage/` owned by one client, the log category private to `LiveValue.swift`; infrastructure clients use only `LoggerClient`; domain clients never use another domain client; a heavy SDK in a `<Name>ClientLive` target.
- **A feature carries everything it owns**: its catalog, its `Analytics/` events, its `Logging/` category — nothing of the feature left in a shared module.
- **Fat domain, lean UI**: does this feature work without its screen? Business decisions in a view or a `Props` builder are in the wrong layer. Features load themselves from an id.
- **New modules**: justified by `architecture.md` → "When to create a module"; named after what's inside, no app prefix, no clash with a dependency's name.

## Precedent to find: modules

For each structural move, the existing example: how the other clients are laid out, how other features register in `AppFeature`, how other bricks are referenced and wrapped.
