# Phase 4: Final project report

**AI Agent for Automated Data Analysis and Visualization (DataPilot)**

## Summary
DataPilot turns a CSV or Excel file into a dashboard with plain-English findings and a chat for follow-up
questions. Six LangGraph agents profile, plan, analyse, visualise, check and report. Computation is done
by pandas; a language model only chooses typed tools and writes the wording, which is then verified.

See the [proposal](01-proposal.md), [literature review](02-literature-review.md),
[design and diagrams](03-architecture.md) and [test report](04-test-report.md).

## What was built
- A full path from upload to answer: validation, profiling, planning, nine typed tools, charting,
  verification, one retry, reporting, session memory and PDF export.
- A React dashboard with KPI cards, interactive charts, an agent trace and a report preview.
- Fallback from Gemini to a local Qwen model to built-in rules.
- "How was this computed?" (the pandas code behind each result, verified by tests), a column explorer,
  and data cleaning into a new copy with CSV download.

## Screenshots
### How was this computed?
![Pandas code](screenshots/13-explain.png)
### Column explorer and cleaning
![Column explorer](screenshots/14-column.png)
![Clean data](screenshots/15-clean.png)
### Upload
![Landing page](screenshots/01-landing.png)
### Dashboard
![Dashboard](screenshots/02-dashboard.png)
### Follow-up questions
![Chat](screenshots/05-chat.png)
### Agent trace
![Agent trace](screenshots/06-trace.png)
### Report preview
![Report](screenshots/07-report.png)
### Light theme and phone layout
![Light theme](screenshots/08-light.png)
<img src="screenshots/09-mobile.png" alt="Phone layout" width="300">
### Bad file
![Friendly error](screenshots/10-bad-file.png)

## Results
In offline mode, 26 of 27 questions were correct on the first run and 27 of 27 after one fix; see the test
report for the limits of that figure. The Gemini and baseline comparisons are **not yet measured**. The
model connections have so far been tested only with a scripted fake model.

## Lessons
- Comparing the first and last month looked like "growth" but was misleading; monthly trends now report
  the high and low points.
- A vague word such as "score" can hijack column matching; named columns now win.
- Looking at the screens found problems that passing tests did not.

## Future enhancements
1. Join several files and read from databases.
2. Forecasting with stated uncertainty.
3. Questions in Tamil and other Indian languages.
4. A stronger Critic that also checks which group each number belongs to.
5. Larger files with a columnar engine such as DuckDB.
6. Saved dashboards and user accounts.
