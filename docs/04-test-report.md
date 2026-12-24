# Phase 4: Test report

## Automated tests
`python run.py test`: **91 tests** pass on Linux (Python 3.13) and, in GitHub Actions, on Ubuntu and Windows (Python 3.12),
24 December 2026.

| Area | What is checked |
|---|---|
| Tools | answers worked out by hand, date handling, invalid and hostile arguments |
| Files | semicolon CSV, Excel, day-first dates, empty, binary, wrong type, ragged rows |
| Agents | all samples end to end, rule planner choices, follow-ups, declining unrelated questions |
| Critic and LLM | wrong numbers and names, retry, fallback order, bad replies, using a scripted fake model |
| Extra features | shown pandas code gives the same numbers as the tools, cleaning, CSV safety |
| API | upload to PDF, friendly errors, safe file names, markup in data, foreign host names |

## Interface checks
Driven in headless Google Chrome at 1440×900, and at 390×844 for the sales dashboard: all three samples,
chat follow-ups, trace drawer, report preview and PDF export, light theme and a bad file. The only console
message was the expected HTTP 400 for the bad file. On Windows, screenshots of the landing page, dashboard, chat, agent trace
and report were taken in Chrome on a GitHub runner (`screenshots` workflow) and looked correct.

## Evaluation method
27 questions (24 single and 3 follow-ups) on the three synthetic samples. Expected answers are computed in
`eval/questions.py` with plain pandas, not with DataPilot's tools. A reply passes when it contains every
expected name or number, allowing for rounding. This is lenient: a reply that also says something wrong
can still pass.

## Results
| System | Correct | Accuracy | Median time | Slowest |
|---|---|---|---|---|
| DataPilot, built-in rules, first run | 26/27 | 96.3% | 0.03 s | 0.114 s |
| DataPilot, built-in rules, after one fix | 27/27 | 100.0% | 0.037 s | 0.115 s |
| **DataPilot agents, `gemini-3.5-flash-lite`** | 27/27 | 100.0% | 2.295 s | 7.838 s |
| Single-prompt baseline, same model | 7/27 (6 on reading) | 25.9% (22.2%) | 2.781 s | 9.083 s |

### Agents against a single prompt
Both used the same Gemini model at the `low` thinking level, on 24 December 2026. The baseline was given the
whole CSV and the question in one prompt and had to work out the answer itself.

- The baseline mostly failed on arithmetic over many rows: totals, counts and averages. For example it gave
  a total revenue of 41,549,413 (correct: 81,626,210) and 129 AIML students (correct: 112).
- DataPilot asks the model only to choose a tool; pandas does the arithmetic.
- The automatic scorer passed one wrong baseline answer (`w01`: it said Mumbai, and mentioned Bengaluru
  later), so 6 of 27 is the fair figure. All 27 agent replies were also read by hand and are correct.
- **Limits of this comparison:** one run each, a small fast model, and a low thinking level. A larger model,
  more thinking or a code-execution tool would likely raise the baseline. The questions are about
  computation, which is where DataPilot's design helps most.
- One agent question was retried after a Gemini server error. Runs in which the model did not answer were
  never scored. Times are for the successful attempt.

To repeat: `python eval/run_eval.py agents --delay 9` and `python eval/run_eval.py baseline --delay 12`.

**Read the offline figures with care.** The questions and the rules were written by the same author, so
they favour the rules. The rules were also adjusted after this run for "coolest" and "how many days":
the first scorer had passed a "coolest city" reply that led with the hottest one. New phrasings will do worse. Times cover the agent graph only, not the browser.

## Failure found
`m03`, "What is the average programming score?", answered with the overall average marks column, because
the word "score" was treated as a synonym for it. A named column now takes priority, and a test covers it.

## Known failure cases
- The rule planner can misread unusual phrasing, or decline a question it could have answered.
- The Critic cannot judge wording that contains no number or highest/lowest claim.
- Correlation and growth describe the data; they do not explain causes.
- Percentage growth of temperatures in °C is computed correctly but is not very meaningful.

## Per question (built-in rules)
| ID | Dataset | Question | First run | After fix | Seconds |
|---|---|---|---|---|---|
| s01 | sales | What is the total revenue? | pass | pass | 0.049 |
| s02 | sales | Which region made the most money? | pass | pass | 0.035 |
| s03 | sales | Which region grew fastest? | pass | pass | 0.041 |
| s04 | sales | What was the total profit in 2025? | pass | pass | 0.039 |
| s05 | sales | How many units did we sell in total? | pass | pass | 0.039 |
| s06 | sales | Which product earns the most revenue? | pass | pass | 0.042 |
| s07 | sales | What is the average discount percentage? | pass | pass | 0.036 |
| s08 | sales | How much revenue came from the Online channel? | pass | pass | 0.044 |
| s09 | sales | How many duplicate rows are in this data? | pass | pass | 0.056 |
| m01 | student_marks | Which department has the best average maths marks? | pass | pass | 0.048 |
| m02 | student_marks | How many students failed? | pass | pass | 0.03 |
| m03 | student_marks | What is the average programming score? | FAIL | pass | 0.028 |
| m04 | student_marks | What percentage of students passed? | pass | pass | 0.029 |
| m05 | student_marks | How strongly are study hours and maths marks related? | pass | pass | 0.038 |
| m06 | student_marks | How many students have attendance below 60? | pass | pass | 0.036 |
| m07 | student_marks | What is the highest physics mark? | pass | pass | 0.031 |
| m08 | student_marks | How many students are in the AIML department? | pass | pass | 0.028 |
| w01 | weather | Which city gets the most rain? | pass | pass | 0.115 |
| w02 | weather | What is the hottest temperature ever recorded in Delhi? | pass | pass | 0.029 |
| w03 | weather | What is the average humidity in Mumbai? | pass | pass | 0.041 |
| w04 | weather | Which month sees the most rainfall? | pass | pass | 0.038 |
| w05 | weather | How many days had heavy rain? | pass | pass | 0.034 |
| w06 | weather | Total rainfall in Chennai in 2024? | pass | pass | 0.032 |
| w07 | weather | Which city is coolest on average by daytime high? | pass | pass | 0.028 |
| f01 | sales | What about East? | pass | pass | 0.037 |
| f02 | sales | What about 2024? | pass | pass | 0.065 |
| f03 | weather | And in Delhi? | pass | pass | 0.035 |

## Per question (Gemini)
| ID | Question | Agents | Baseline, checked by hand |
|---|---|---|---|
| s01 | What is the total revenue? | pass | FAIL |
| s02 | Which region made the most money? | pass | FAIL |
| s03 | Which region grew fastest? | pass | FAIL |
| s04 | What was the total profit in 2025? | pass | FAIL |
| s05 | How many units did we sell in total? | pass | FAIL |
| s06 | Which product earns the most revenue? | pass | pass |
| s07 | What is the average discount percentage? | pass | FAIL |
| s08 | How much revenue came from the Online channel? | pass | FAIL |
| s09 | How many duplicate rows are in this data? | pass | FAIL |
| m01 | Which department has the best average maths marks? | pass | pass |
| m02 | How many students failed? | pass | FAIL |
| m03 | What is the average programming score? | pass | FAIL |
| m04 | What percentage of students passed? | pass | FAIL |
| m05 | How strongly are study hours and maths marks related? | pass | FAIL |
| m06 | How many students have attendance below 60? | pass | pass |
| m07 | What is the highest physics mark? | pass | pass |
| m08 | How many students are in the AIML department? | pass | FAIL |
| w01 | Which city gets the most rain? | pass | FAIL |
| w02 | What is the hottest temperature ever recorded in Delhi? | pass | pass |
| w03 | What is the average humidity in Mumbai? | pass | FAIL |
| w04 | Which month sees the most rainfall? | pass | pass |
| w05 | How many days had heavy rain? | pass | FAIL |
| w06 | Total rainfall in Chennai in 2024? | pass | FAIL |
| w07 | Which city is coolest on average by daytime high? | pass | FAIL |
| f01 | What about East? | pass | FAIL |
| f02 | What about 2024? | pass | FAIL |
| f03 | And in Delhi? | pass | FAIL |

## Platforms
The workflow in `.github/workflows/test.yml` installs, tests, starts and uses the app on Ubuntu and Windows.
Both passed on 24 December 2026. The model paths are not run there, since no key or model is available.
