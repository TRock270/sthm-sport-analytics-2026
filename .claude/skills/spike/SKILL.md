---
name: spike
description: Run a time-boxed feasibility spike (max 3 hours of work) for strategy idea A, B or C in Phase 1 and write a spike report with a go/no-go signal.
argument-hint: "[A|B|C]"
disable-model-invocation: true
---
Run the Phase 1 spike for idea $ARGUMENTS.

1. Read the idea's section and its "Spike-Plan" in docs/strategy/01_three_ideas.md. Branches: A = `spike/idea-a-fog`, B = `spike/idea-b-board`, C = `spike/idea-c-portfolio`. Create the branch from the newest `phase/2-data` if it exists (better data), otherwise from `main`.
2. Work in `spikes/<idea>/` (a scratch folder on the spike branch only). Quick, honest code is fine; still never modify data/raw and never code DNP as 0. If clean data from Phase 2 is not ready, apply the minimal fixes needed (DNP handling, position primary groups) and say so in the report.
3. Compute exactly what the spike plan asks for, plus one chart that would be the idea's signature visual in rough form.
4. Write `docs/strategy/spikes/idea-<a|b|c>-<name>.md` with: what was computed, the numbers (with n and intervals), the go/no-go criterion and whether it was met, surprises, effort estimate for the full version, the biggest risk seen, and open questions. Tag statements E/A/J.
5. Commit the report on the spike branch, then copy the report (only the report, not the spike code) to `phase/1-strategy` and commit it there as `[P1] spike <idea> report`.
6. Log the work in docs/logs/ai_usage_log.md.
7. Tell Tom in German in at most 6 lines: result, go/no-go, what it means for the decision.
