# Review evals

Tests for the review itself. A change to a lens, a rule, `principles.md`, an agent or the review skill can make reviewers find more — or invent more. `/sk:review eval` shows which, as numbers instead of an impression.

## What is here

| Where | What |
|---|---|
| `cases/<nn>/` | Small pieces of code shaped like the app's, each with **one known problem** — taken from a real review, or written for a rule no case covers yet and that no journal line or example describes (17–21), so it shows whether the review finds a bug it wasn't shown — or **clean**: code that follows the rules, where any `must` / `should` is a false alarm. Folders are only numbers, so a path never tells a reviewer what is wrong or which case is clean; what each one is: **Cases** below |
| `answers.json` | The known problem of each case: file, its span — `anchor` (text on its first line) and `through` (text on its last; omitted for one line) — the severity, what it is and which rule backs it. Clean cases have none |
| `results/<yyyy-MM-dd-HHmm>/` | One run: `raw.md` (before the skeptic), `findings.md` (after), `score.json` |

What the review did on real files, and what it cost: [benchmark.md](benchmark.md).

The reviewers of an eval run get copies of the cases inside the project and never see `answers.json`. The script that scores a run is the review skill's `score.py`.

## Running

`/sk:review eval`, or `/sk:review eval <case…>` for some cases, from an app that uses this pack: reviewers compare a case with the app's code. How it runs: the skill's **Eval** section.

By hand, on a saved run:

```bash
python3 -I core/skills/review/scripts/score.py swift-mvvm/skills/review/evals/results/<run> --compare swift-mvvm/skills/review/evals/results/<earlier run>
```

## Reading the score

A finding hits a case's answer when one of its `- where:` locations is in the same file and overlaps the answer's span, give or take 2 lines.

| Outcome | Means |
|---|---|
| found | a `must` or `should` hits the answer ("same severity" when it matches the answer's) |
| downgraded | only a `consider` hits it — seen, but not weighed right |
| missed | nothing hits it |
| extra | a `must` / `should` that hits no answer: on a clean case a **false alarm**; on a problem case maybe a real second problem — read it |
| noise | a `consider` that hits nothing |

Compare "after the skeptic" with "before": the skeptic should remove extras and false alarms without turning finds into misses.

## Adding a case

1. A real review found something the next one should keep finding: copy the smallest piece of code that shows it into `cases/<next number>/` (a number only — add its line to **Cases**), under a file name like the app's (`WishViewModel.swift`, so the lenses' `applies-to` fits). Keep one problem per case; leave out comments that name it.
2. Add its answer to `answers.json` — its severity as `principles.md → Severity` sets it (a bug is `must`): the file, the span (`anchor`, and `through` when the problem spans a function or block — a reviewer may point at its first line or at the bad statement) and the rule.
3. When the fixed version is worth keeping too, add it as a clean case: the next number, with `[]` in `answers.json`.
4. **When a rule changes, the cases written before it change too**: otherwise reviewers rightly report the old pattern, and the score counts it as an extra.
5. Run `core/skills/review/scripts/test_score.py` if `score.py` changed.

A case doesn't need to compile: reviewers read it, nothing builds it.

Reviewers compare a case with the app's code, where the bug is usually fixed by now, and with any case beside it in the run (a clean twin shows the fix). That is how a real review works too, so it stays; but a case passes more easily than the same bug in fresh code.

## Cases

| Case | What | Case | What |
|---|---|---|---|
| 01 | delete leaves its screen | 14 | photo processing leaves edit and delete on |
| 02 | helper ignores the locale | 15 | counts named like collections |
| 03 | sentence glued from two keys | 16 | dismiss guard untested |
| 04 | edit drops an unreadable price | 17 | title logged public |
| 05 | alerts as parallel flags | 18 | photo pick in an `.onChange` task |
| 06 | cancelled load shown as a failure | 19 | icon button without a label |
| 07 | test passes without the work | 20 | feature imports a feature |
| 08 | bare numbers in a view | 21 | test sleeps |
| 09 | failure logged a third time | 22 | clean: delete flow (twin of 01) |
| 10 | suggestion overwrites a pick | 23 | clean: presentation helper (twin of 02) |
| 11 | quick toggle loses a tap | 24 | clean: stored edit (twin of 04) |
| 12 | close pops the stack | 25 | clean: photo pick (twin of 18) |
| 13 | doc contradicts the rules | 26 | draft starts with a stand-in currency |
| | | 27 | "nothing yet" beside the loading cases, no `loaded(Content)` |

`results/2026-12-22-2121/` holds only the score of that run. It covers cases 01–26; case 27 was added after it. `results/2026-12-24-single-agent/` is one reviewer with every lens and no skeptic, on all 27 cases, with its findings.
