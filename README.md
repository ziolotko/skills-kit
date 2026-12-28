# Skills Kit

[![tests](https://github.com/ziolotko/skills-kit/actions/workflows/tests.yml/badge.svg)](https://github.com/ziolotko/skills-kit/actions/workflows/tests.yml)

A Claude Code plugin with the skills I share between my projects. The main one is a **code review by AI agents that I test like any other code**: it has known answers to find, a score, and a price in tokens.

I'm an iOS developer. I built it for my own app, so the first packs are Swift and MVVM, but the core knows no language.

**In short**

- Agents look for what needs judgement. Scripts and linters do everything else, before the first token is spent.
- On 60 real files with 23 known problems, both current setups found all 23. The team of six agents now costs **6.6M tokens instead of 10.5M**.
- Every number here comes with [what it doesn't prove](#what-these-numbers-dont-prove).

## How the review works

```mermaid
flowchart LR
  A[Scope] --> B[Linters and scripts]
  B --> P[One task per reviewer:<br>its files, rules and places to check]
  P --> ONE[Small scope:<br>one agent, every lens]
  P --> TEAM[Finished feature:<br>one agent per lens]
  TEAM --> S[Skeptic]
  ONE --> R[Report]
  S --> R
  R --> G[I choose what to fix]
```

1. **A script prepares everything.** [`prepare.py`](core/skills/review/scripts/prepare.py) finds the changed files, runs the project's linters and gives each reviewer only its own files and rules. If a file has no reader, the review doesn't start.
2. **Lenses, not one big prompt.** Structure, SwiftUI, concurrency, tests, docs and product requirements are judged separately: by one agent on a small change, by six on a finished feature.
3. **Every finding needs a rule behind it.** No rule, no finding. It goes to *rule gaps* instead, with the cheapest way to close the gap.
4. **A skeptic tries to refute** the findings where a mistake would cost most: the serious ones, and those a reviewer wasn't sure of.
5. **Agents can't touch the code.** Reviewers can only read and search. What to fix is my decision.
6. **Each review should make the next one smaller.** When a pattern could have caught a problem, the report proposes a linter rule for it.

A finding looks like this:

```
### CONCURRENCY-1 [must] A quick second tap on the analytics switch is lost
- where: `ProfileViewModel.swift:55-70`
- backed by: `concurrency.md → ViewModels and views`; principle "The person's choice wins"
- evidence: `current.analyticsConsent != consent else { return }`
- why it matters: the screen updates only after the first write comes back. Tap on, then off
  quickly, and the second tap is dropped: consent stays granted.
- suggestion: always write the chosen value
- confidence: high
```

## How I know it works

I put 23 known problems (10 bugs, 13 broken rules) back into a copy of my app and gave every setup the same 60 files, 215 KB. Same model, same effort. The answers were kept outside.

| Setup | Bugs | Broken rules | Findings | Tokens |
|---|---|---|---|---|
| Built-in Claude Code review | 9/10 | 12/13 | 26 | 1.8M |
| My first version, one agent | 9/10 | 12/13 | 23 | 2.7M |
| My first version, team | 10/10 | 12/13 | 42 | 10.5M |
| **This kit, one agent** | **10/10** | **13/13** | 26 | 2.7M |
| **This kit, team** | **10/10** | **13/13** | 39 | **6.6M** |

Tokens are for the whole session, cached ones included. All six runs, with details: [benchmark.md](swift-mvvm/skills/review/evals/benchmark.md).

### What I learned

- **A list beats a sterner sentence.** Three problems were missed although the agent had the code and the rule open. Making the instruction stricter didn't help. Now a script lists every place a rule applies to, and the agent has to answer one question at each.
- **The number of messages decides the price.** Every message carries everything the agent has read so far. Reading in batches, searching before opening a file, and giving the skeptic only the findings that matter cut the tokens of the team's agents by almost half.
- **More agents isn't automatically better.** For an everyday change one agent with good rules is the better deal. The team earns its price on a finished feature, where it finds more, mostly missing tests.

### What these numbers don't prove

- Each setup ran once. One problem more or less can be luck.
- I wrote the lists knowing which three problems had been missed, so finding those three isn't a blind result. The other 20 had nothing changed for them.
- One of the 13 broken rules was counted by hand in the last two rows: the finding names the right guard, but the script looks for the line of its test.
- The team missed a probable data loss that a single agent had reported. I changed a lens because of it and haven't measured that change yet.
- My rules were written after these bugs. A project without such rules would see other numbers.

There is also a small regression set for the review itself: [27 cases](swift-mvvm/skills/review/evals), 23 with one known problem and 4 clean ones, scored by a script. I haven't rerun it since the review moved into this kit.

## What is inside

| Skill | What it does |
|---|---|
| [`/sk:review`](core/skills/review/SKILL.md) | reviews changes, chosen files or the whole project |
| [`/sk:setup`](core/skills/setup/SKILL.md) | connects a project: finds its stack, picks the packs, brings in their rules, checks what is missing |
| [`/sk:implement`](core/skills/implement/SKILL.md) | takes one task from the request to finished work: a plan I approve, code with tests, verify until it passes, one review |
| [`/sk:verify`](core/skills/verify/SKILL.md) | proves the project has no leaked keys, passes its linters, builds and passes its tests. A script does it, with a strict pass or fail. With a `gate` in the project's settings, a [hook](core/skills/verify/scripts/gate.py) sends an agent back when it wants to finish without a passed verify |
| [`/sk:create`](core/skills/create/SKILL.md) | makes a new skill, but first asks for proof that it is needed |

`review` is the one I have measured. `verify`, `setup` and `create` are newer: their scripts have tests, but I have used them little so far. `implement` is new and hasn't been measured yet.

A **skill** holds the steps. A **pack** holds what is true for one stack, so a new language needs no change in the scripts:

```
core/             every project gets it
  skills/           implement, verify, review, setup, create
  agents/           reviewer, skeptic, advisor
  scripts/          what every skill can use
swift/            pack: Swift and SwiftUI
  rules/            how code is written
  skills/review/    what Swift adds to the review: lenses, examples
  tools/            its own checks, one of them on the syntax tree
swift-mvvm/       pack: MVVM with clients, on top of swift
```

Two files worth opening: [`principles.md`](core/skills/review/principles.md), on how a reviewer thinks and what counts as a finding, and [`mistakes.md`](swift/rules/mistakes.md), a journal of bugs that took real effort to find.

## Try it

You need Claude Code and Python 3, and `gitleaks` for `/sk:verify`. The Swift pack also uses SwiftFormat, SwiftLint and a Swift toolchain.

```
/plugin marketplace add ziolotko/skills-kit
/plugin install sk@skills-kit
```

Then, in a project, run `/sk:setup`, and from the next session:

| Command | What it reviews |
|---|---|
| `/sk:review` | what changed against the main branch |
| `/sk:review <paths>` | those files or folders |
| `/sk:review all` | the whole project |
| `/sk:review deep` | the same as above, plus a debate about better approaches |
| `/sk:review eval` | the review itself |

`--one` and `--team` overrule the choice between one agent and six. Reviews aren't free: each report ends with what it cost.

What differs in one project stays in that project, in `.claude/kit.json`:

```json
{
  "packs": ["swift-mvvm"],
  "tools": { "SwiftLint": false },
  "ignore": [".agents"]
}
```

The packs' rules are copied to `.claude/rules/<pack>/`, so Claude also reads them while it writes code. They are like build output: each session start brings them up to the kit, git doesn't see them, and one edited in the project is reported, never overwritten.

The project's own rules live beside them in `.claude/rules/`, its own lenses in `.claude/review/lenses/`. How to change the kit itself: [CONTRIBUTING.md](CONTRIBUTING.md).

The rules mention `Kit…` packages. Those are my own shared Swift packages, and they aren't part of this repository.

License: [MIT](LICENSE).

---

Olena Zola · [linkedin.com/in/olenazola](https://www.linkedin.com/in/olenazola)
