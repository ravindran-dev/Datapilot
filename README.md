# DataPilot

An AI agent for automated data analysis and visualization. Upload a CSV or Excel file and a team of
agents profiles it, charts it, explains it and answers follow-up questions. All numbers are computed by
pandas.

![Dashboard](docs/screenshots/02-dashboard.png)

## Features
- Upload CSV or Excel, or pick a sample; six agents analyse it with a live trace.
- KPI cards, interactive charts (change type, expand, PNG, data table) and insight cards.
- Chat with follow-ups, and a PDF report.
- **How was this computed?** shows the pandas code behind a chart or answer. Tests run that code and compare.
- **Column explorer:** click a column for its statistics and chart, without the AI model.
- **Clean data:** remove duplicates or fill gaps into a new copy, then download it as CSV.

## You need
- Python 3.11 or newer
- Node.js 20.19 or newer (only to build the interface)
- Optional: a [Gemini API key](https://aistudio.google.com/apikey), and/or [Ollama](https://ollama.com) with `qwen3.5:4b`

## Install and run
```bash
python run.py install     # once
python run.py             # opens http://127.0.0.1:8000
python run.py test        # tests
python run.py eval        # offline evaluation
```
On Linux the command may be `python3`.

## Choose the model
`python run.py install` creates `.env`. Put your key there:

```
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-key
LLM_FALLBACK=ollama
```

Order of use: **Gemini**, then **local Qwen** if Gemini fails, then **built-in rules**. A failed model is
skipped for a minute. If Qwen is not in memory yet, the rules answer at once while it loads for next time. Set `LLM_PROVIDER=mock` to use no model at all. Never commit `.env`.

With the local fallback, run `ollama pull qwen3.5:4b` once. Loading it took about 2.5 minutes on the
development laptop (model stored on a USB drive).

**Free-tier limits:** Gemini's free daily limits differ a lot between models and can be as low as 20 requests.
Check yours at <https://aistudio.google.com/rate-limit> before a demo.

## Sample data
`samples/` holds three **synthetic** datasets made by `samples/generate.py` with fixed seeds.

## Layout
```
backend/app/   agents, tools, llm, memory, api, report
backend/tests/ unit, agent and API tests
frontend/src/  React interface
eval/          questions with known answers and the runner
docs/          phase documents
```

## Limits
One table per session, descriptive analysis only, English questions. Without a model, the built-in rules
understand common phrasings but not every sentence. The Critic checks numbers and highest/lowest names;
it cannot judge every kind of wording.
