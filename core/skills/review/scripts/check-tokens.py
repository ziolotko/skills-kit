"""Shows what every agent of a review cost, and stops an agent type from quietly growing heavy again.

Usage: python3 -I check-tokens.py [--max-start 25000] <transcript.jsonl or folder>...

Claude Code keeps each agent's transcript in
`~/.claude/projects/<project>/<session>/subagents/agent-*.jsonl`. For each one, prints its type, the context it
started with, its largest context, its steps, and its tokens: new input, input read from the cache, output.
Exits non-zero when an agent started above `--max-start`: that means it carries tools or instructions a reviewer
doesn't need.
"""
import argparse
import json
import pathlib
import sys


def steps(transcript: pathlib.Path) -> tuple[str, list[dict]]:
    """The agent's type and the usage of each step. A step is written once per block, so the last one counts."""
    kind, usage = "unknown", {}
    for line in transcript.read_text().splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            # An agent stopped in the middle leaves its last line cut off.
            continue
        message = entry.get("message") or {}
        if entry.get("type") == "assistant" and message.get("usage"):
            kind = entry.get("attributionAgent") or kind
            usage[message["id"]] = message["usage"]
    return kind, list(usage.values())


def new_input(step: dict) -> int:
    return step.get("input_tokens", 0) + step.get("cache_creation_input_tokens", 0)


def cached_input(step: dict) -> int:
    return step.get("cache_read_input_tokens", 0)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-start", type=int)
    parser.add_argument("transcripts", type=pathlib.Path, nargs="+")
    options = parser.parse_args()

    files = []
    for path in options.transcripts:
        files += sorted(path.glob("agent-*.jsonl")) if path.is_dir() else [path]

    total, heavy = [0, 0, 0], []
    for file in files:
        kind, usage = steps(file)
        if not usage:
            continue
        contexts = [new_input(step) + cached_input(step) for step in usage]
        cost = [
            sum(map(new_input, usage)),
            sum(map(cached_input, usage)),
            sum(step.get("output_tokens", 0) for step in usage),
        ]
        total = [before + added for before, added in zip(total, cost)]
        print(
            f"{file.stem} ({kind}): start {contexts[0]:,}, peak {max(contexts):,}, {len(usage)} steps; "
            f"new {cost[0]:,}, cached {cost[1]:,}, output {cost[2]:,}"
        )
        if options.max_start and contexts[0] > options.max_start:
            heavy.append(f"HEAVY START: {file.stem} ({kind}) began with {contexts[0]:,} tokens")
    print(f"total {sum(total):,}: new {total[0]:,}, cached {total[1]:,}, output {total[2]:,}")
    print("\n".join(heavy), end="\n" if heavy else "")
    return 1 if heavy else 0


if __name__ == "__main__":
    sys.exit(main())
