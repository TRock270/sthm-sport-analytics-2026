---
name: judge
description: Simulate the judging panel on the strategy options, the storyline, the deck or the executive summary, scored on the official rubric, with the biggest point losses and fixes.
argument-hint: "[target: strategy | deck | summary | path]"
disable-model-invocation: true
---
Run a simulated judging round on: $ARGUMENTS (default: whatever is most recent among strategy options, storyline, deck, executive summary).

1. Delegate to the judge-panel subagent. Give it the target files and docs/strategy/01_three_ideas.md section 1 (what a typical submission would look like).
2. Return: per-judge scores per criterion (1-10) with one sentence each, weighted totals, the 5 biggest point losses with concrete fixes, and "what would you remember tomorrow?".
3. Compare with the previous judging round if one exists in docs/strategy/judging/ and show the change.
4. Save the result to docs/strategy/judging/<YYYY-MM-DD>_<target>.md and offer a DeepSeek T3 packet for an independent second panel.
