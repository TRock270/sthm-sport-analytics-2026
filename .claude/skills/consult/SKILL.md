---
name: consult
description: Prepare a self-contained consultation packet (and, if needed, a checked upload folder of at most 5 files) for Qwen, DeepSeek, Perplexity, Gemini or Codex following the consultant playbook, and log it. Use when a phase plans a consultant slot or when an independent second opinion would help.
argument-hint: "[qwen|deepseek|perplexity|gemini|codex] [topic]"
disable-model-invocation: true
---
Prepare a consultation packet for $0 on the topic: $ARGUMENTS

1. Read docs/workflow/02_ai_consultants_playbook.md (task -> tool -> model -> mode matrix, upload rules, quotas, templates T1-T13) and docs/workflow/03_consultant_tools.md. Pick the template, model and mode from the matrix:
   - Critique and ideation run with search OFF.
   - Research runs with search ON or in Deep Research.
   - If the matrix says a different tool fits better than $0, say so before writing.
   - Check quotas:
     - Codex: max 4 slots; used slots are listed in docs/logs/ai_usage_log.md.
     - Perplexity: about 3 Pro Searches per day and 1 Research per month.
     - Gemini: Deep Research is limited.
   - If a quota is used up, propose an alternative.
2. Write `consultations/$0/<YYYY-MM-DD>_<topic-slug>_PACKET.md` in English.
   - Above the paste line, add the header block from the playbook (Tool, Model, Mode, Attachments, Upload check, Quota used, Blind).
   - The consultant knows nothing about us, so include:
     - role;
     - a short case summary (client, decision, data, rules that matter for this question, rubric weights if relevant);
     - what we have done;
     - the exact question and constraints;
     - a required answer format (numbered claims, confidence high/medium/low, facts vs opinions marked, max length).
   - For search or research runs, add: "Do not use or quote data from pro-football-reference.com or other sports-reference.com sites."
3. If attachments help (max 5 files), copy them into `consultations/$0/<YYYY-MM-DD>_<topic-slug>_UPLOAD/`.
   - Allowed: a sanitized method description, aggregate tables from supplied fields only, figures from supplied fields only, data-free code, a sanitized deck PDF.
   - Never: anything from `data/`, name-level tables, or nflverse/PFR-derived values.
   - Run `python .claude/skills/consult/check_upload.py <folder>` and fix every finding until it prints "Upload check: passed". Then read every file once more yourself.
4. Data safety check of the packet text (CLAUDE.md hard rule 13): no raw rows from the supplied dataset, no Pro-Football-Reference/nflverse values (AV, games, starts, draft fields), no match statistics or conclusions derived from them (not even qualitative; say only "a check against public draft records was run"), no keys or personal data. Only schema, aggregates of supplied fields, method descriptions and code. End the packet with "Data check: passed".
5. Keep chat packets under about 1,500 words. For blind tasks (ideation, critique sent to two tools, replication) do not include our own ideas, results or code beyond what the task needs.
6. Read the next free ID from docs/logs/ai_usage_log.md right before writing. Add a row with status "pending" whose Tool column names tool, model and mode (e.g., "Qwen (Qwen3.8-Max, thinking ON, search OFF)"). Before committing, check that no ID is duplicated: `grep -o "^| AI-0[0-9]*" docs/logs/ai_usage_log.md | sort | uniq -d` must print nothing. Stage explicit paths only.
7. Tell Tom in German:
   - which tool, model and mode to use, in a new chat;
   - which files to upload from `_UPLOAD/` (max 5);
   - to paste everything below the line unchanged;
   - to save the full reply as `..._RESPONSE.md` next to the packet, noting at its top any mode that differed;
   - then to run `/ingest-consult <path>`.
