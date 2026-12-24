# Phase 1: Literature review

**How these sources were checked:** each arXiv page linked below was opened on 24 December 2026, and its
title, authors, date and abstract were read. The summaries are based on those abstracts, not on a full
reading. Read a paper before quoting details from it.

## Agent foundations
- **Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models" (2022).**
  <https://arxiv.org/abs/2210.03629>. Interleaves reasoning traces with actions, so a model can plan,
  call an external source and handle exceptions. *Used here:* the split between planning and tool execution.
- **Shinn et al., "Reflexion: Language Agents with Verbal Reinforcement Learning" (2023).**
  <https://arxiv.org/abs/2303.11366>. Agents reflect on feedback in words and use it on the next attempt.
  *Used here:* the Critic sends its specific complaints back for one retry. Our feedback comes from a
  rule-based check, not from the model judging itself.
- **Wu et al., "AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation" (2023).**
  <https://arxiv.org/abs/2308.08155>. A framework for applications built from conversing agents.
  *Contrast:* we use a fixed LangGraph graph, which is easier to predict, test and explain.

## Automated analysis and visualization
- **Dibia, "LIDA: A Tool for Automatic Generation of Grammar-Agnostic Visualizations and Infographics
  using Large Language Models" (2023).** <https://arxiv.org/abs/2303.02927>. A pipeline of summarizer,
  goal explorer, code generator and infographic modules. *Related:* we also summarise the data before
  asking a model. *Different:* LIDA generates and executes visualization code; DataPilot does not.
- **Yang et al., "MatPlotAgent: Method and Evaluation for LLM-Based Agentic Scientific Data
  Visualization" (2024).** <https://arxiv.org/abs/2402.11453>. Query understanding, code generation with
  debugging and visual feedback, plus a 100-case benchmark. *Related:* a feedback step improves output.
- **Hong et al., "Data Interpreter: An LLM Agent For Data Science" (2024).**
  <https://arxiv.org/abs/2402.18679>. Breaks a data-science task into a graph of subtasks and verifies
  generated code step by step. *Different:* it is far more general, at the cost of running generated code.
- **Wolter et al., "Multi-Agent Data Visualization and Narrative Generation" (2025).**
  <https://arxiv.org/abs/2509.00481>. A multi-agent pipeline that deliberately moves critical logic out of
  the model into deterministic components. *Closest in spirit* to our design.

## Survey
- **Sun et al., "A Survey on Large Language Model-based Agents for Statistics and Data Science" (2024).**
  <https://arxiv.org/abs/2412.14222>. Reviews planning, reasoning, reflection, multi-agent collaboration
  and interfaces in data agents, and open challenges.

## Gap this project addresses
Several of the systems above write and run code. That is flexible, but it needs a sandbox and the user
must trust the code. For a student-scale tool we trade flexibility for safety and checkability: a fixed
tool set, plus automatic verification of the numbers in the written answer.
