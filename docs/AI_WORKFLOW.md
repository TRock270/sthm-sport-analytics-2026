# How I worked with AI on this project

I had two weeks, no teammates and a deck that had to hold up under eight minutes of questions from judges. So I set the project up for Claude Code as a small, rule-bound team: one main session that writes code, read-only reviewers that try to find what is wrong, and gates that stop a phase until the checks pass. The configuration is in [`.claude/`](../.claude/). Every substantive AI contribution is logged with its verification in [docs/logs/ai_usage_log.md](logs/ai_usage_log.md).

## Phases and gates

The work ran in six phases on their own git branches (strategy, data, analysis, validation, recommendations, deliverables). `/phase-start` opens a phase with its exit criteria. `/phase-gate` checks each criterion with evidence (a file, a test result, a number), runs `run_all.py` and pytest, calls the reviewers below, and merges into `main` with a `gate-<n>` tag only after I said yes. Nothing passed on assertion alone.

## Reviewer agents

All four are read-only. They can run Python checks but cannot change files.

- [data-auditor](../.claude/agents/data-auditor.md): raw checksum, DNP and NA handling, merges with `validate=` and row counts, exclusions as counted rules, codebook in sync with the dataset.
- [red-team](../.claude/agents/red-team.md): attacks each finding with selection, missing data, small samples, label changes and rule changes since 2020, and proposes a test that separates the alternative explanation from mine.
- [rules-auditor](../.claude/agents/rules-auditor.md): checks deck, summary, codebook and README against the case rules, including a search for causal wording.
- [judge-panel](../.claude/agents/judge-panel.md): three simulated judges score a draft against the published criteria and list the questions they would ask.

## Guardrails

- A PreToolUse hook ([protect_paths.py](../.claude/hooks/protect_paths.py)) blocks any write into `data/raw/`. The settings deny reading `.env` and force pushes.
- [Rules](../.claude/rules/) for data handling (DNP is never 0, no row deleted, every recode a rule with a count), Python style and plain writing.
- `/log-decision` records each decision as evidence, assumption or judgment (D-001 to D-102 in [docs/logs/decision_log.md](logs/decision_log.md)).

## Outside models

Other models got self-contained packets through `/consult`: blind ideation, a methods red team, a blind replication of the core model (Codex), and deck reviews. A checker script ([check_upload.py](../.claude/skills/consult/check_upload.py)) flags uploads that contain name-level rows or terms that point to third-party values, and I read every file before it went out. They received the schema, aggregates, method descriptions and code. Small exceptions are logged (AI-017, AI-083). The packets themselves are not in this repository, and neither are the case rules and planning notes the agents read (`docs/rules/`, `docs/strategy/`, `CLAUDE.md`), so some paths named in `.claude/` do not resolve here.

## What stayed with me

I chose the question, the tests and their pass criteria before the results, signed the hand-checked draft corrections, re-checked samples of every AI look-up, and decided what went into the deck. Every number shown on a slide is traced back to its table by a script.
