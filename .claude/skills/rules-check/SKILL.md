---
name: rules-check
description: Audit a file, folder or deliverable against the competition rules and the compliance checklist. Use before commits that touch deliverables, before gates, and whenever Tom asks whether something is allowed.
argument-hint: "[scope: path or 'all']"
---
Audit "$ARGUMENTS" (default: all changed files on this branch versus main) against the competition rules.

1. Delegate the audit to the rules-auditor subagent with the scope above. It reads docs/rules/01 to 04 and checks the relevant R-IDs.
2. Return its findings as a table: R-ID | status (pass / fail / unclear) | evidence (file:line or slide) | fix.
3. For every fail, propose the smallest fix. Do not edit deliverables without Tom's OK; fixes to code or docs on the current phase branch are fine.
4. If a rule is ambiguous, quote the exact wording from the case packet, state our safe reading, and add the question to docs/rules/04_clarifications_log.md under open questions.
