---
paths:
  - "**/*.swift"
  - "**/Package.swift"
---
# Architecture

Every app is assembled from two worlds:

1. **KIT** (my shared Swift packages, not part of this repository) — bricks that know nothing about any app: logging, foundation helpers, networking, keychain, auth, image cache. Each brick is its own Swift package with its own tests.
2. **The app** — everything about that product: models, data, features, its own design system.

## Dependency direction

Inward only, never a cycle:

```
App target → Features → Presentation → Domain → KIT
                              └──────→ DesignSystem
```

- **A KIT brick never imports an app module**, and never depends on a DI library. It offers `live`, `noop` / test values; the app registers them (see `clients.md`).
- **Features never import each other.** The app's root feature (`AppFeature`) composes them; they meet only through Domain types, routes included (the models of `NavigationClient`).
- **The design system knows no Domain types.** Components take `Props` built from plain values.
- **Presentation is the bridge**: how domain values look on screen (a list's colour, a wish's card `Props`, «8 бажань»), shared by several features. It knows Domain and the design system, never a feature. Something only one feature uses stays in that feature — except how a domain value is written (a date, a price, a birthday): that lives in `Presentation` from its first caller, so it is written one way everywhere and isn't repeated.
- **Domain models depend on Foundation only** (plus swift-tagged, `KitFoundation`, and `KitMacros` for `@Init`, which runs at compile time). They carry no display formatting or UI order — a price's text, an avatar's letter, a picker's order belong in `Presentation` or the feature.
- **Each target declares exactly the modules it imports**, no more and no fewer: SwiftPM lets a missing one through when another dependency brings it in; `/sk:review` checks it with `check-imports.py`.
- **Every manifest has the same shape** — app packages and KIT bricks alike: `Package(...)` first and classic; under it `// MARK: - Targets` with an enum of the package's own targets (`Feature`, `Client`, `Library`, `Brick`) and a function that makes a target with its path, settings and `<Name>Tests` target (`feature(_:uses:testsUse:)`, `client(…)`, `library(…)`, `brick(…)`); then `// MARK: - Modules …` with `enum Module`, every module its targets may import, its package and its `Target.Dependency`. A dependency is a `Module` case, never a string, so a typo doesn't compile. A few dozen lines, no generated DSL. Copy the shape from a sibling manifest (`KitLogging/Package.swift` for a brick). A tool package under `.claude/` (`args-lint`) is one executable target with no modules of its own: its manifest stays plain.
- **The app target is thin**: `@main`, live dependency setup, entitlements. No feature code.

## App packages

| Package | Products |
|---|---|
| `Packages/DesignSystem` | `DesignSystem` — this app's look: tokens, fonts, components |
| `Packages/Domain` | `Models` and one target per client under `Clients/` — every dependency the app injects, bricks included (`WishlistsClient`, `SettingsClient`, `NavigationClient`…) — a thin layer over a brick where a brick does the work |
| `Packages/Presentation` | `Presentation` — how domain values look on screen, shared by features |
| `Packages/Features` | one target per feature + `AppFeature` (the root: composes features, owns the `AppRouter`). Nothing that isn't a feature |

Each target has one responsibility. No "Utils", "Common", "Shared" or "Helpers" module: a grab-bag every feature imports couples everything to everything, and nothing ever leaves it.

**Module names say what is inside, without the app's or the domain's name**: `Models`, `WishlistsClient`, `NavigationClient`, `LoggerClient`, `DesignSystem`, `Presentation`, `WishlistsFeature` — each app is its own workspace, so they never meet. Never a name a dependency already uses (`Dependencies` is swift-dependencies) or a common type's name (`Data`).

## A feature carries everything it owns

A feature target is self-contained: its texts, its product events and its log category live in it, not in a shared module. Remove the folder and nothing about the feature is left behind.

```
Sources/<Name>Feature/
  <Name>View.swift, <Name>ViewModel.swift, …
  Resources/Localizable.xcstrings          its texts (see localization.md)
  Analytics/AnalyticsEvent+<Name>Feature.swift   its product events, internal (see analytics.md)
  Logging/LogCategory+<Name>Feature.swift        its log category, internal (see logging.md)
```

- **A folder exists when it has something in it**: no events → no `Analytics/` folder.
- **Shared modules hold only what is shared**: no registration or "dependencies" module; each brick the app injects gets its own client. Every module keeps its own log category (a feature in `Logging/`, a client in its `LiveValue.swift`).

## Where shared code goes

Code used in more than one place goes to the **narrowest home that fits what it is**, never to a shared bucket:

| What it is | Where it goes |
|---|---|
| A domain type (a list, a wish, money) | `Models` |
| Data access, a system API, a side effect | its own client target (`WishlistsClient`; plus `<Name>ClientLive` if it links a heavy SDK) |
| How a domain value looks on screen, used by several features | `Presentation` |
| Behaviour or menu rows several features share (picking a photo, a wish's menu) | `Presentation` |
| A visual component, a token, a button style | the app's `DesignSystem` |
| Infrastructure with no knowledge of the app (a cache, a parser, lossy decoding, stream helpers) | its own KIT brick, named after its area (`KitImageCache`, `KitCodable`, `KitAsync`) |
| A test helper | `KitTestSupport` (generic) or the test target itself (app-specific) |
| Used by one feature only | that feature |

- **A design system stays with its app** until a second app really uses the same look. A shared one built "for later" ends up serving one app and slowing the others.
- **Infrastructure goes to KIT as a brick of its own**, one package per area, not as a folder inside the app: then it has its own tests and README, and an app links only the bricks it needs.
- **A standard-library extension needs a home**: an area brick (`KitAsync` for `AsyncStream`) or the one module that uses it. Never a file per type (`Bool.swift`, `CGFloat.swift`) in a shared module.

## KIT bricks

- **Prefix `Kit`**: `KitLogging`, `KitNetworking` — bare names clash with popular packages.
- **One package per brick**, its own `Package.swift`, tests and `README.md` (what it does, how to use it, its rules).
- **Interface / LiveValue / TestValue** files at the top, models in `Models/`, like a client (see `clients.md`).
- **Minimum platform = the oldest one the brick's code needs**, not the app's.
- **A heavy SDK gets its own brick** (`KitAuthGoogle`, a crash-reporting log destination) so apps and previews that don't need it never link it.
- **The app references bricks by local path**.
- **Final form, no TODOs** (see `mistakes.md`).
- **A brick that can hit a broken invariant takes a logger** — `logger: Logger = .noop`, like `FileStore` and `Router` — and logs `fault` with `assertionFailure`: it never fails silently, and needs no dependency library.
- **The app never extends a brick's mechanism** (`extension Router`, `extension AppRouter`): a change of behaviour goes into the brick with its tests; only the navigation client's `LiveValue.swift` builds `AppRouter.live`.

## When to create a module

- **A new KIT brick**: the code would be the same in another app, with no knowledge of this one. If in doubt, it starts in the app and moves to KIT once it clearly knows nothing about the app.
- **A new app target**: a new feature, or logic shared by two unrelated features that has its own test surface.
- **Not for one caller**: what only one client or feature uses stays inside it.

## Third-party libraries

Only when writing it ourselves would be unreasonable, and each one approved separately. The approved list lives in the app's `CLAUDE.md`.

## Fat domain, lean UI

- **A feature works without its screen.** Its decisions can be driven from a test with no view at all; if they can't, some of them live in the view.
- **Features load themselves from an id**, so any entry point works: list tap, deep link, notification.
- **Views are thin**: they render state and forward intents to the ViewModel (see `mvvm.md`).
