---
paths:
  - "**/*.swift"
---
# Analytics and Consent

All analytics go through `KitAnalytics` (read its `README.md`). One `Analytics` fans every record out to its destinations: the console now, a provider brick (Amplitude, PostHog…) later.

## Consent first

- **Opt-in.** A pseudonymous id is still personal data (GDPR), and storing it on the device needs consent (ePrivacy). Nothing is sent until the person says yes.
- **Three states, never a `Bool`**: `notAsked` / `granted` / `denied`. A new install and an unknown stored value are `notAsked`. An old "on by default" flag is **not** consent: it becomes `notAsked`.
- **`Analytics` starts disabled** in the live registration and is enabled only when the saved consent is `granted`.
- **Asking**: a sheet on first launch. «No» and «Yes» look exactly alike (same style, size, position weight) — no nudging. It can't be swiped away; it must be answered.
- **Withdrawing is as easy as giving**: a switch in the profile. Turning it off also tells destinations to forget the person.
- **No Apple ATT prompt** unless the app really tracks in Apple's sense (ads, IDFA, ad attribution, data brokers). First-party product analytics is not tracking.
- The app's privacy policy and App Store privacy label describe what is collected.

## Events

- **Events are factories** in the feature that sends them: `<Feature>/Analytics/AnalyticsEvent+<Feature>.swift`, internal, so names never appear as loose strings and a feature carries its events with it. Names start with the feature's subject (`wishlist_created`, `wish_deleted`) so they stay unique across the app.
- **Parameters are `AnalyticsValue`s**, never `Any`. They never carry personal data: no names, titles of lists or wishes, links, prices, free text — only flags, counts, enum cases, ids of nothing personal.
- **Screens** are reported by the router (`analytics.screen(…)`), not by ViewModels.
- **Every event is listed in the app's specs** in the same change (in my app: the "Analytics" requirement of each OpenSpec capability): together these lists are the contract with the future provider.

## Destinations

- A destination receives `AnalyticsRecord`s synchronously, in call order, and **keeps that order**: hand records to slow work through one `AsyncStream` or a serial queue, never a new `Task` per record.
- A provider SDK lives in its own brick, so apps and previews that don't need it never link it.
