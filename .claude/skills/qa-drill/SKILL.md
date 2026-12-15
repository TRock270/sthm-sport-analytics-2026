---
name: qa-drill
description: Build or update the Q&A bank for the 8-minute question round - the hardest likely judge questions with evidence-backed 30-second answers - and optionally prepare a DeepSeek drill packet.
disable-model-invocation: true
---
Build or update docs/qa/qa_bank.md.

1. Read the current storyline/deck, the stability scorecard, the assumptions register and the limitations.
2. Use the red-team and judge-panel subagents to generate the 20 hardest questions judges are likely to ask. Cover: data quality and DNP, small samples, causality, the drafted-outcome limitation, position definitions, time periods and football changes (NIL, portal, realignment), "why not just scout the SEC", implementation cost, how to revise the plan, AI use.
3. For each: why a judge would ask, a 30-second answer in plain English using only our evidence (cite the file or appendix slide), and the evidence gap if the answer is weak. Mark the weak ones.
4. Rank by likelihood x damage. The top 8 need a backup appendix slide; list which exist and which are missing.
5. Offer a DeepSeek T4 packet for an interactive drill and tell Tom in German which 3 questions to practice first.
