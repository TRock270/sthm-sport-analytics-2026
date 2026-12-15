---
name: phase-start
description: Start a project phase. Switches to the phase branch, loads the phase plan and exit criteria, updates the phase status and sets up the task list. Use when Tom says to begin a phase.
argument-hint: "[phase number 1-8]"
disable-model-invocation: true
---
Start phase $ARGUMENTS of the STHM project.

1. Read the section for phase $ARGUMENTS in docs/workflow/01_phases_and_branches.md and the current docs/logs/phase_status.md.
2. Run `git status`. If there are uncommitted changes, stop and ask Tom how to handle them.
3. Check that the previous gate is passed. Exception: phase 2 may start while phase 1 is open. If a gate is missing, tell Tom what is missing and ask whether to continue anyway.
4. Create or switch to the branch: from an up-to-date `main`, `git switch -c phase/<n>-<slug>` (slugs: 1-strategy, 2-data, 3-analysis, 4-validation, 5-recommendations, 6-deliverables, 8-rehearsal; phase 7 uses `release/submission`). If the branch exists, `git switch` to it.
5. Update docs/logs/phase_status.md (CURRENT_PHASE, EXPECTED_BRANCH, NEXT_MILESTONE, board row) and commit it as `[P<n>] start phase`.
6. Create a task list from the phase's work packages and exit criteria. The last task is always "Run /phase-gate".
7. List the consultant slots planned for this phase (docs/workflow/02_ai_consultants_playbook.md) and offer to prepare the first packet.
8. Tell Tom in German, in at most 8 lines: goal, deliverables, exit criteria, planned consultants, and the first concrete step you will take now.
