---
paths:
  - "deliverables/**"
  - "README.md"
---
# Deliverable rules

Presentation (R-P1 to R-P5)
- Max 12 slides; only title, references and appendix are excluded. Agenda, divider and "Questions/Thank you" slides count toward the 12. The talk must fit 12:00; we rehearse to 11:00 and keep a 10:00 cut ready.
- Order: answer first (slide 1 or 2), then decision and objective, approach, evidence, priorities, limitations, implementation. Limitations and implementation get their own visible space.
- Action titles: each title is a full sentence with the takeaway ("Small-school edge rushers carry the most unexplained value"), not a topic ("Edge rushers").
- One message and at most one main chart per slide. Every number on a slide traces to a file in `outputs/tables/` (put the file name in the speaker notes).
- Mark the status of claims: evidence, assumption or judgment (a small tag or consistent color).
- Uncertainty visible: intervals, n, or the stability score. No bare rankings.
- Charts: colorblind-safe palette, labels over legends, sorted meaningfully, no pie/3D/dual axes, readable at the back of a lecture hall (min 14 pt on charts).
- Submit .pptx and an identical .pdf. Appendix: method details, stability checks, data forensics, codebook excerpt, AI disclosure, Q&A backup slides with an index.

Executive summary (R-E1, R-E2)
- Everything fits on one page, figures and tables included (the mail says "no more than one page"; this is stricter than the packet): problem, findings, recommendations, limitations. References may go on a second page.
- Every claim traces to submitted evidence (R-S4).

Dataset and codebook (R-D1 to R-D3, R-B1 to R-B9)
- The submitted dataset is exactly the file the analysis reads. Variable names are identical in dataset and codebook.
- Prefer external fields we are allowed to redistribute. If the analysis needs a field that may not be redistributed, this conflicts with R-D1/R-S3: raise it with Tom at the Phase 2 gate and log the decision (options: drop the field, ship derived values only, or ship IDs + fetch script with a clear README note).

README (R-F2)
- File organization, software requirements, execution order (`python run_all.py`), major cleaning decisions, external sources and licenses, AI disclosure table.

Writing
- Follow `.claude/rules/writing.md` for all prose in deliverables.
