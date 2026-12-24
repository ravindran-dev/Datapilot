# Five-minute demo

**Before you start:** run `python run.py`, open the page once, and check the badge at the top. To have the
Qwen backup ready, run `ollama run qwen3.5:4b --keepalive 60m ""` a few minutes before. Without that, the
built-in rules answer if Gemini fails.

| Time | Do | Say |
|---|---|---|
| 0:00 | Landing page | "People have data but not analysis skills. DataPilot gives charts and answers, and every number is computed, not guessed." |
| 0:30 | Click **Retail sales** | "Six agents now work in order. You can see which one is running." |
| 1:00 | Point at KPIs, quality ring, charts | "The Profiler found missing values, duplicates and outliers." |
| 1:40 | Change a chart type, open its table, download PNG | "The Visualizer returns a JSON spec, so the chart can be redrawn without recomputing." |
| 2:10 | Ask *Which region grew fastest?* | "The Planner picked the trend tool; pandas computed the growth." |
| 2:40 | Ask *What about East?* | "Memory: SQLite holds the previous plan, so the follow-up is understood." |
| 3:10 | Open **Agent trace** | "Each agent, its tool, the arguments and the time taken." |
| 3:30 | Open **How was this computed?** under the answer | "The exact pandas steps. You can check any number yourself." |
| 3:40 | Click the **revenue** column, then **Clean data** | "Explore without the AI, and clean into a copy; the original is never changed." |
| 3:50 | **Report**, then **Export PDF** | "The same verified content as a report." |
| 4:20 | **New file**, drop a non-CSV file renamed to `.csv` | "Bad input gives a clear message, not a crash." |
| 4:40 | Summarise | "Typed tools, no code execution, a Critic that checks numbers, and it still works offline." |

**If time is short,** skip the bad-file step.

# 15 likely viva questions

**1. What makes this agentic rather than a script?** A Planner decides which tools to run for each goal,
agents share state, a Critic can send work back, and memory carries context between questions.

**2. Why six agents instead of one prompt?** Each has one job and can be tested alone. Only planning and
wording need a language model; computing and checking are plain code.

**3. How do you stop hallucinated numbers?** Numbers come from pandas. The Critic extracts every number in
the model's text and requires a matching computed value, allowing for rounding. Otherwise it asks for a
rewrite, then replaces the claim.

**4. Can the Critic miss errors?** Yes. A correct number attached to the wrong group in a multi-result
overview, or a misleading phrase with no number, can pass. It is a strong filter, not a proof.

**5. Why not let the LLM write pandas code?** Generated code could be wrong or harmful and needs a sandbox.
Typed tools are less flexible but safe and testable.

**6. What is LangGraph doing here?** It holds the state, runs the nodes along the edges, handles the two
conditional routes (skip analysis, or retry) and streams our progress events.

**7. What is the shared state?** A typed dictionary with the question, profile, plan, results, draft,
charts and retry count.

**8. How does memory work?** SQLite stores each session's profile and messages, including the tool calls
behind every answer. A follow-up reuses them.

**9. What if Gemini is down or rate limited?** The local Qwen model is tried, then the rule-based planner.
The trace shows a notice, so the switch is never hidden.

**10. What is offline mode?** Rules match words in the question to columns, values and intents and build
the same typed tool calls. It is not canned output: it works on your own files.

**11. What about prompt injection from the file?** The file is marked as data, and only a summary is sent.
Even a fooled model can only call read-only analysis tools.

**12. How are outliers found?** Values outside 1.5 × the interquartile range below Q1 or above Q3. They are
reported, not removed.

**13. How did you evaluate it?** 27 questions with answers computed separately in pandas. With the same
Gemini model, the agents answered 27/27 and a single prompt holding the whole file answered 6/27. It was one
run with a small model, mostly on computation questions. See `docs/04-test-report.md`.

**14. Why server-sent events and not WebSockets?** Updates only flow from server to browser, and SSE is
plain HTTP, so it is simpler.

**15. What would you improve?** Multiple tables, forecasting, larger files, more languages and a stronger
Critic. See the final report.
