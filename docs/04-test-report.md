# Phase 4: Test report

## Automated tests
`python run.py test`: **90 tests passed** on Linux (Python 3.13), 24 December 2026.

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
message was the expected HTTP 400 for the bad file. Windows has **not** been tested.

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
| DataPilot with Gemini | not yet measured | | | |
| Single-prompt baseline (Gemini) | not yet measured | | | |

To fill the last two rows: add the key to `.env`, then run `python eval/run_eval.py agents --delay 5` and
`python eval/run_eval.py baseline --delay 5`.

**Read the offline figures with care.** The questions and the rules were written by the same author, so
they favour the rules. New phrasings will do worse. Times cover the agent graph only, not the browser.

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
