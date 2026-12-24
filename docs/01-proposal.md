# Phase 1: Project proposal

**Title (no. 66):** AI Agent for Automated Data Analysis and Visualization
**Product name:** DataPilot · VI Semester, Agentic AI Systems (Project-Based Learning)

## Problem statement
Students, teachers and small businesses often have data in a spreadsheet but not the skills to clean it,
choose the right analysis, pick a suitable chart and explain the result. Spreadsheet tools need the
user to know what to ask for. A general chatbot can explain things, but when it does arithmetic over
pasted rows the user cannot tell whether a number is right.

**Goal:** a user uploads a CSV or Excel file and gets charts, plain-English findings and answers to
follow-up questions, where every number can be traced to a computation.

## Objectives
1. Profile any tabular file: column types, missing values, duplicates, outliers and a quality score.
2. Plan the analysis with an agent that selects from a fixed set of typed tools.
3. Compute all results with pandas, never with the language model.
4. Choose a chart for each result and explain it in plain English.
5. Check each written claim against the computed numbers, with one retry.
6. Answer follow-up questions using the session's memory.
7. Show every agent step live, and export a PDF report.
8. Keep working without an internet connection or API key.

## Novelty
This project does not claim a new algorithm. Its contribution is a combination aimed at trust:

- **No generated code is executed.** The model can only fill in validated tool arguments.
- **A rule-based Critic** rejects any number in the model's text that the tools did not produce, and
  any "highest/lowest" claim that names the wrong group. Rejected text is replaced by wording built
  from the computed results.
- **Three levels of availability:** a hosted model, then a local model, then built-in rules.
- **Visible reasoning:** the user can open the trace and see each agent, tool, input and duration.

## Scope
**In scope:** one `.csv` or `.xlsx` table per session (up to 20 MB and 200,000 rows), English questions,
descriptive analysis (summaries, grouping, ranking, correlation, trends, outliers, distributions).

**Out of scope:** forecasting and model training, joining several files, databases as a source, causal
claims, user accounts and multi-user hosting.

## Expected outcomes
A working web application, its source code with tests, the four phase documents and a measured
evaluation on three sample datasets.
