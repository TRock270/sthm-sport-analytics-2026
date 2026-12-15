---
name: ingest-consult
description: Evaluate a consultant reply (Qwen, DeepSeek, Perplexity, Gemini, Codex) claim by claim, verify what can be verified (Crossref for every DOI, a URL for every event), record adoption decisions and update the logs.
argument-hint: "[path to the _RESPONSE.md file]"
disable-model-invocation: true
---
Process the consultant reply at $ARGUMENTS.

1. Read the reply, its matching `_PACKET.md` (header: tool, model, mode, attachments) and any note at the top of the reply about a different mode. If the mode actually used is unclear, ask Tom. If he does not know, infer it from the reply (e.g., post-release sources or "search results" wording mean search was ON) and log it as "inferred".
2. Extract every substantive claim or suggestion. For each decide: adopt, adopt after verification, reject, or park, with a one-line reason. Verify factual claims before adopting them:
   - Data claims: run code on our data (read-only, scratchpad).
   - References: resolve every DOI through `https://api.crossref.org/works/<doi>` and compare title, authors, year, journal, volume and pages. Look up missing or wrong DOIs with a Crossref bibliographic query or a web search. Take findings from the abstract or publisher page only; otherwise mark "finding unverified, read before citing".
   - Events and dates: confirm with a URL, preferably a primary source (league, NCAA, club, AP, peer-reviewed).
   - Consultants are often confidently wrong: in our first runs 4 of 12 DeepSeek DOIs pointed to unrelated papers and Qwen misattributed authors. A plausible claim is not evidence.
3. If another consultant answered the same packet, compare them: agreements, disagreements, and which side our data or sources support.
4. Write `<same name>_REVIEW.md`. In its header, record tool, model and mode, and whether the mode is confirmed or inferred. Add a table: # | claim | decision | reason | verification | follow-up task.
5. Update docs/logs/ai_usage_log.md (contribution, verification, status, mode) and docs/logs/decision_log.md for every adopted change. Read the next free ID right before writing and check for duplicate IDs (`uniq -d`) before committing; stage explicit paths only. Park follow-ups in docs/logs/phase_status.md under the phase they belong to.
6. Summarize for Tom in German in at most 8 lines, starting with the one or two points that change our plan, if any.
