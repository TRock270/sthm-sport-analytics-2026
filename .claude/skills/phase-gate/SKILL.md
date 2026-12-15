---
name: phase-gate
description: Check whether the current phase meets its exit criteria and, with Tom's OK, merge it into main and tag the gate. Use at the end of every phase.
disable-model-invocation: true
---
Run the phase gate for the current phase (see docs/logs/phase_status.md).

1. List the exit criteria of the phase from docs/workflow/01_phases_and_branches.md. Check each one with evidence (file, test output, number). No criterion passes on assertion alone.
2. Run `python run_all.py` (or the part that exists so far) and `pytest -q`. Report failures.
3. Run the rules-auditor subagent on the diff `git diff main...HEAD` and on any changed deliverable. For data phases also run the data-auditor subagent; after analysis phases run the red-team subagent.
4. Update docs/rules/03_compliance_checklist.md (tick only with evidence), docs/logs/decision_log.md, docs/logs/assumptions_register.md, docs/logs/ai_usage_log.md.
5. Report to Tom in German: a table criterion | pass/fail | evidence, then open risks. Do not merge on any fail unless Tom explicitly accepts the risk (log that as a decision).
6. If Tom confirms: commit remaining changes, `git switch main`, `git merge --no-ff <phase-branch> -m "Gate <n>: <phase name>"`, `git tag gate-<n>`, then update docs/logs/phase_status.md to the next phase and commit on main as `[P<n>] gate passed`.
7. Suggest the next step (usually `/phase-start <n+1>`).
