# The review on real files

Six runs on 27 December 2026. A private iOS app, 60 files (215 KB), 23 known problems put back into them: 10 bugs and 13 broken rules. Same model and effort (Opus 5.6, high), linters off, each setup ran **once**, so one problem more or less can be luck.

| | Bugs | Rules | Findings | Tokens, agents | Tokens, whole session |
|---|---|---|---|---|---|
| Built-in review | 9/10 | 12/13 | 26 | no agents | 1.8M |
| Before the kit, one agent | 9/10 | 12/13 | 23 | 1.8M | 2.7M |
| Before the kit, team | 10/10 | 12/13 | 42 | 8.6M | 10.5M |
| Kit, one agent | 9/10 | 11/13 | 23 | 1.2M | 2.3M |
| Kit, one agent, `Walk` | 10/10 | 13/13 | 26 | 1.9M | 2.7M |
| Kit, team, `Walk`, cheaper steps | 10/10 | 13/13 | 39 | 4.7M | 6.6M |

Tokens include cached ones. In the last two rows one of the 13 was counted by hand: the finding names the untested guard, and the script looks for the line of its test.

## What it showed

- **One agent for everyday reviews, the team for finished features**: it finds more, mostly about tests, for about 2.4 times the tokens.
- **A list beats a sterner sentence.** Three problems were missed with their code and rules open. A stricter line in a lens didn't help with one of them; a `## Walk` list, with a question at every place, did for all three.
- **The number of messages decides the cost**, because each one carries everything read before it. Batching reads, searching before opening and a narrower skeptic together cut the tokens of the team's agents almost by half.
- **Compaction doesn't save tokens in a review**: the reviewer opens the same files again. One agent with `Walk` compacted near 370,000 tokens; on the team nobody came near it.
- Linters alone point at 6 of the 23, for no agent tokens.

## What it doesn't prove

- The `Walk` lists were written knowing the three misses, so finding those three is not a blind result. The other 20 are.
- The team missed one probable data loss that one agent saw: an unreadable photo id makes the clean-up delete the photo. The concurrency lens now gets the mistakes journal for it. **No run has tried that change.**
- The rules were written after these bugs. A project without such rules would see other numbers.
