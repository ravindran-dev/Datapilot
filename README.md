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

<!-- about-the-author:start -->

<br />

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=6,11,20&height=120&section=header&text=About%20the%20Author&fontSize=30&fontColor=ffffff&fontAlignY=65&animation=fadeIn" width="100%" alt="About the Author" />

<a href="https://github.com/ravindran-dev">
  <img src="https://avatars.githubusercontent.com/ravindran-dev?size=220" width="110" alt="Ravindran S" />
</a>

<h3>Ravindran S</h3>

<a href="https://github.com/ravindran-dev">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=500&size=16&duration=2800&pause=900&color=7F3FF2&center=true&vCenter=true&width=520&height=32&lines=AI+%26+ML+Engineer;Linux+%26+Systems+Builder;Full-Stack+Developer;Edge+AI+%C2%B7+Wayland+%C2%B7+Rust" alt="AI & ML Engineer · Linux & Systems Builder · Full-Stack Developer" />
</a>

<p>
  <img src="https://img.shields.io/badge/B.E.%20CSE%20(AI%20%26%20ML)-Chennai%20Institute%20of%20Technology-7F3FF2?style=flat-square" alt="B.E. CSE (AI & ML), Chennai Institute of Technology" />
  <img src="https://img.shields.io/badge/Based%20in-Chennai%2C%20India-1f2937?style=flat-square" alt="Chennai, India" />
</p>

<sub>I build keyboard-first Linux desktops, small and fast edge-AI models, and full-stack products that run where people need them.</sub>

<br /><br />

<table>
  <tr>
    <td align="center" width="25%"><img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Animals/Penguin.png" width="36" alt="" /><br /><b>Linux &amp; Systems</b><br /><sub>Wayland desktops, Arch tooling, kernel-level security</sub></td>
    <td align="center" width="25%"><img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Hand%20gestures/Brain.png" width="36" alt="" /><br /><b>Edge AI &amp; ML</b><br /><sub>Sub-1 GFLOP vision models, local LLM agents</sub></td>
    <td align="center" width="25%"><img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Objects/Laptop.png" width="36" alt="" /><br /><b>Full-Stack</b><br /><sub>FastAPI, TypeScript and Next.js, native Kotlin</sub></td>
    <td align="center" width="25%"><img src="https://raw.githubusercontent.com/Tarikul-Islam-Anik/Animated-Fluent-Emojis/master/Emojis/Objects/Keyboard.png" width="36" alt="" /><br /><b>R NVIM</b><br /><sub>A fast, keyboard-first Neovim setup</sub></td>
  </tr>
</table>

<br />

<img src="https://skillicons.dev/icons?i=py,cpp,rust,go,ts,react,fastapi,pytorch,linux,arch,docker,aws&theme=dark" alt="Python, C++, Rust, Go, TypeScript, React, FastAPI, PyTorch, Linux, Arch, Docker, AWS" />

<br /><br />

<a href="https://ravindran-dev.github.io"><img src="https://img.shields.io/badge/Portfolio-ravindran--dev.github.io-7F3FF2?style=for-the-badge&logo=googlechrome&logoColor=white" alt="Portfolio" /></a>
<a href="https://github.com/ravindran-dev"><img src="https://img.shields.io/badge/GitHub-ravindran--dev-181717?style=for-the-badge&logo=github&logoColor=white" alt="GitHub" /></a>
<a href="https://www.linkedin.com/in/ravindran-s-982702327"><img src="https://img.shields.io/badge/LinkedIn-Ravindran%20S-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white" alt="LinkedIn" /></a>
<br />
<a href="https://leetcode.com/u/ravindrans_dev/"><img src="https://img.shields.io/badge/LeetCode-ravindrans__dev-FFA116?style=for-the-badge&logo=leetcode&logoColor=111111" alt="LeetCode" /></a>
<a href="https://stackoverflow.com/users/32134462/ravindran-s"><img src="https://img.shields.io/badge/Stack%20Overflow-Ravindran%20S-F58025?style=for-the-badge&logo=stackoverflow&logoColor=white" alt="Stack Overflow" /></a>
<a href="mailto:ravindrans.dev@gmail.com"><img src="https://img.shields.io/badge/Email-ravindrans.dev%40gmail.com-EA4335?style=for-the-badge&logo=gmail&logoColor=white" alt="Email" /></a>

<br /><br />

<a href="https://github.com/ravindran-dev"><img src="https://img.shields.io/github/followers/ravindran-dev?label=Follow%20%40ravindran-dev&style=social" alt="Follow @ravindran-dev" /></a>

<sub>If this project helped you, a star on the repo means a lot.</sub>

<img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=6,11,20&height=90&section=footer" width="100%" alt="" />

</div>

<!-- about-the-author:end -->
