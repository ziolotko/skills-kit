---
lenses: [structure]
---
# Example: A well-built option nobody asked for

## Context

A new `ChipView` takes a `size` parameter with three cases. Every caller in the app passes `.regular`.

## Finding

```
### STRUCTURE-2 [should] `ChipView.Size` has one value in use
- where: `DesignSystem/Sources/DesignSystem/Components/Chip/ChipModel.swift:8`
- backed by: `mistakes.md → During the work` ("Build what was asked. No extra options"); principle "Earns its place"
- evidence: `enum Size { case small, regular, large }` — 6 call sites, all `.regular`
- why it matters: two of the three sizes are untested and undesigned in dark mode and at large Dynamic Type, and every reader has to wonder where they're used.
- suggestion: drop `Size` and keep the regular metrics; add a size when a screen needs one.
- confidence: high
```

## Why this matters

The implementation of the extra sizes was fine; the finding is that they shouldn't exist. Ask whether a thing is needed before judging how it's built.
