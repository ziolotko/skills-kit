---
lens: docs
rules: []
docs: [CLAUDE.md]
applies-to: ["**/*.md", ".claude/*.json", "**/*.yml", "**/*.yaml", "**/*.sh"]
skips: ["openspec/**"]
---
# Lens: Docs and Instructions

`CLAUDE.md`, rule files, skills, lenses, READMEs, plans, the settings of tools — they get read by every future session and copied into code, so a wrong sentence spreads. Review them like code.

## Look at

- **Claims match the code**: every type, module, file, path, command or behaviour a document names exists and works as described. Open the code and check; a stale name is a `must` in a rule file or skill, a `should` elsewhere.
- **No contradictions**: between rule files, between a rule and a skill, between `CLAUDE.md` and the code layout, between a README and its brick's API.
- **One home per fact**: a rule stated in full in two files will drift; one states it, the other points to it. A document outside `.claude/rules/` (a plan, a README, a product page) never restates a rule: it names the rule (`error-handling.md → Showing errors`), and a claim about behaviour names the rule or the code that does it.
- **House voice**: English; short; the rule first, then why; examples marked CORRECT / WRONG where they help; no history of how it was decided (that belongs in `DECISIONS.md`).
- **Skills and lenses**: the paths they tell an agent to read exist; the steps would work if followed literally.
- **Every sentence earns its place**: without it, would someone write different code? If not, it goes.
- **Plans say whether they are current**: a planning document starts with `Status: current` or `Status: historical`. Old names in a historical one are fine; a current one, or a document `CLAUDE.md` tells agents to read, must match the code.

## Precedent to find

How sibling documents in the same folder are shaped (headings, tables, length) — a new one matches them.

## Not this lens

The code itself: open it by search, to check a claim. `openspec/` (product).
