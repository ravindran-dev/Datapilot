# Phase 1: Literature review

**How these sources were checked:** each paper linked below was downloaded from arXiv on 24 December 2026.
Its abstract was read, with the contribution, limitation or conclusion sections where the paper has them.
This was a targeted reading, not a cover-to-cover one.

## Agent foundations
- **Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models" (2022).**
  <https://arxiv.org/abs/2210.03629>. Interleaves reasoning traces with actions, so a model can plan,
  call an external source and handle exceptions. The authors report limits of the
  prompting-only setup. *Used here:* the split between planning and tool execution.
- **Shinn et al., "Reflexion: Language Agents with Verbal Reinforcement Learning" (2023).**
  <https://arxiv.org/abs/2303.11366>. Agents reflect on feedback in words and use it on the next attempt.
  The authors note it can still settle on a
  poor local solution and uses a limited sliding-window memory. *Used here:* the Critic sends its specific
  complaints back for one retry. Our feedback comes from a rule-based check, not from the model judging itself.
- **Wu et al., "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation" (2023).**
  <https://arxiv.org/abs/2308.08155>. A framework for applications built from conversing agents.
  *Contrast:* we use a fixed LangGraph graph, which is easier to predict, test and explain.

## Automated analysis and visualization
- **Dibia, "LIDA: A Tool for Automatic Generation of Grammar-Agnostic Visualizations and Infographics
  using Large Language Models" (2023).** <https://arxiv.org/abs/2303.02927>. A pipeline of summarizer,
  goal explorer, code generator and infographic modules. Its stated
  limits include depending on the model knowing the charting grammar. *Related:* we also summarise the data
  before asking a model. *Different:* LIDA generates and executes visualization code; DataPilot does not.
- **Yang et al., "MatPlotAgent: Method and Evaluation for LLM-Based Agentic Scientific Data
  Visualization" (2024).** <https://arxiv.org/abs/2402.11453>. Query understanding, code generation with
  debugging and visual feedback, plus a 100-case benchmark. The authors
  note the benchmark may not cover discipline-specific needs. *Related:* a feedback step improves output.
- **Hong et al., "Data Interpreter: An LLM Agent For Data Science" (2024).**
  <https://arxiv.org/abs/2402.18679>. Breaks a data-science task into a graph of subtasks and verifies
  generated code step by step. *Different:* it is far more general, at the cost of running generated code.
- **Wolter et al., "Multi-Agent Data Visualization and Narrative Generation" (2025).**
  <https://arxiv.org/abs/2509.00481>. A multi-agent pipeline that deliberately moves critical logic out of
  the model into deterministic components. It still has the model write
  Plotly code, which is executed with retries; the authors report occasional syntax errors and recommend a
  human check of each step. *Closest in spirit* to our design, and it also uses Pydantic for structured output.

## Survey
- **Sun et al., "A Survey on Large Language Model-based Agents for Statistics and Data Science" (2024).**
  <https://arxiv.org/abs/2412.14222>. Reviews planning, reasoning, reflection, multi-agent collaboration
  and interfaces in data agents, and open challenges.

## Gap this project addresses
Several of the systems above write and run code. That is flexible, but it needs a sandbox and the user
must trust the code. For a student-scale tool we trade flexibility for safety and checkability: a fixed
tool set, plus automatic verification of the numbers in the written answer.

## One line each, for the viva
| Paper | If asked "what did you take from it?" |
|---|---|
| ReAct | Separate the thinking from the acting. |
| Reflexion | Feed specific mistakes back and try again, with a limit. |
| AutoGen | Agents can be composed by conversation; we chose a fixed graph to stay predictable. |
| LIDA | Summarise the data before asking the model about it. |
| MatPlotAgent | Checking the output and correcting it helps. |
| Data Interpreter | Running generated code is powerful but needs verification; we avoid running it. |
| Wolter et al. | Keep critical logic out of the model. |
| Sun et al. | The overview of the field and its open problems. |
