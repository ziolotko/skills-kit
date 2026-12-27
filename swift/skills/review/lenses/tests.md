---
lens: tests
rules: [testing.md]
docs: []
applies-to: ["**/Tests/**", "**/*Tests.swift", "**/*.xctestplan", "**/Storage/**"]
---
# Lens: Tests

Whether the tests prove what our code decides — and whether code in scope has the tests it needs. Read the code under test, not only the tests.

## Look at

- **Coverage of decisions**: every state transition; every failure path next to its success path; decoding of unknown values (one unknown → `unsupported`, the rest still loads); parsers on real fixtures; pure logic in components.
- **Missing tests**: a parser, a storage format or other logic in scope without tests for its decisions is a `should` (a `must` for anything on a golden rule, like reservations).
- **What not to test**: synthesized conformances, default values, inits that only assign — tests of the compiler are noise to remove.
- **Shape**: Swift Testing; only what the test uses is stubbed; `#require` instead of force unwraps; `@Test(arguments:)` for the same check over inputs; names say the behaviour.
- **Determinism**: no sleeps; clocks injected (`ImmediateClock`, `TestClock`); streams through `whileAppeared` and `waitUntil`; no real Application Support, network or shared state between tests.
- **Real assertions**: a test that would still pass if the code under test were deleted or inverted is a finding. For every "nothing happened" `#expect` (`stats == nil`, `calls.isEmpty`, `alert == nil`), check the starting value: if it already satisfies the expectation, the test needs a sign that the work ran first (example 05).
- **Wiring**: a new test target is in the scheme and the test plan.

## Walk

- **Guards**: `^\s*guard\b(?:(?!\bguard\b)[\s\S]){0,400}?else\s*\{\s*return\s*\}` — Which test gives it an input it must refuse (a stale value, a second tap, an answer that is no longer current)? A test with accepted input only passes without the guard: a `should`, with the guard and the nearest test in `where`. Leave out a guard that only unwraps what can't be missing there.

## Precedent to find

How sibling tests set up the same kind of thing, and which helpers already exist. A hand-rolled helper that duplicates one is a finding.

## Not this lens

The production code's own style or structure — only what the tests need from it.
