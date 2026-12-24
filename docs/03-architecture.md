# Phase 2: System design

## Architecture
```mermaid
flowchart LR
  U([User]) --> UI[React dashboard]
  UI -- upload, questions --> API[FastAPI]
  API -- server-sent events --> UI
  API --> G[LangGraph agents]
  API <--> DB[(SQLite: profile, chat history)]
  API --> PDF[ReportLab PDF]
  G --> T[Typed pandas tools]
  T --> F[(Uploaded file)]
  G -.schema and results.-> L{LLM}
  L -.-> Ge[Gemini]
  Ge -. fails .-> Q[Local Qwen via Ollama]
  Q -. fails .-> R[Built-in rules]
```

## Workflow: input, reasoning, action, output
```mermaid
flowchart TD
  S([File or question]) --> P[Profiler]
  P --> PL[Planner]
  PL -- data cannot answer --> RP[Reporter]
  PL --> A[Analyst]
  A --> V[Visualizer]
  V --> C[Critic]
  C -- no tool could run, first time --> PL
  C -- wrong number or name, first time --> A
  C -- passed, or retry used up --> RP
  RP --> O([Charts, insights, answer])
```

## Agents
| Agent | Input | What it does | Uses LLM |
|---|---|---|---|
| Profiler | file | column types, missing, duplicates, outliers, quality score, KPIs | no |
| Planner | goal or question, schema, history | ordered list of tool calls | yes (rules as backup) |
| Analyst | plan | runs the tools, then drafts the explanation | yes, wording only |
| Visualizer | results | chart type and JSON chart spec, from the shape of the result | no |
| Critic | draft, charts, results | verifies numbers and names; one retry | no |
| Reporter | verified claims | final answer; unverified claims replaced by computed wording | no |

**Shared state** (`backend/app/agents/state.py`): mode, file path, question, history, profile, plan,
results, errors, draft, charts, attempt counter, problems and rejected claims.

**Retry limit:** `MAX_RETRIES = 1`, so the graph always ends.

## Tools
`describe`, `aggregate`, `group_by`, `top_n`, `correlation`, `trend`, `outliers`, `distribution`,
`data_quality`. Each has a Pydantic schema that forbids unknown fields.

## Quality score
`0.5 × completeness + 0.25 × uniqueness + 0.25 × share of numeric values inside the 1.5 × IQR limits`,
rounded down.

## Safety
- The model sees the schema, statistics and three sample rows, then the computed results. It never
  receives the whole file. Result rows can contain values from the file.
- File text is wrapped in `<data>` tags and declared to be data, not instructions. Even if a model
  obeyed an instruction hidden there, it could only call the read-only tools.
- The server listens on `127.0.0.1` only and rejects other host names.

## Technology choices
| Need | Choice | Why |
|---|---|---|
| Agent graph | LangGraph | explicit nodes, edges and state; streams custom events |
| Analysis | pandas | reliable, testable arithmetic |
| API | FastAPI with server-sent events | simple one-way live updates |
| Memory | SQLite | no server to install |
| Models | Gemini, then Qwen in Ollama | hosted quality with a local backup |
| UI | React, Vite, TypeScript, Tailwind, ECharts | fast build, interactive charts |
| PDF | ReportLab | installs with pip on Windows and Linux |

## Module plan
`tools/` loading, profiling, analysis · `agents/` six agents and graph · `llm/` providers and fallback ·
`memory/` SQLite · `api/` routes · `report/` PDF · `frontend/src/` pages, components, charts · `eval/`.

## Proposed timeline
| Weeks | Phase | Output |
|---|---|---|
| 1–2 | Problem and literature | proposal, literature review |
| 3–4 | Design | diagrams, module plan |
| 5–9 | Build: tools, agents, API, UI, LLM | prototype with tests |
| 10–12 | Testing and reporting | evaluation, final report, demo |
