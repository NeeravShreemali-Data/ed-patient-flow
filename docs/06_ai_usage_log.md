# AI usage log

This project was built with an AI coding assistant (Claude). This log records what the assistant
drafted, how the work was checked, and what changed after review.

## What the assistant drafted

- The simulation, SQL, Python analysis, forecast, charts, Power BI model and pages, and tests.
- The commentary writer and its checker.
- The documents.

It also ran the live test of the commentary writer on my laptop, and opened, checked and saved the report
in Power BI Desktop there.

## How the work was checked

- **Hand-built visits** with known answers test the intervals, visits that cross midnight, the exact
  4-hour and 8-hour boundaries, the CTAS grouping and the 90th percentile.
- **Reconciliation:** visits by hour, by weekday and by triage level each add up to the same total.
- **Repeatability:** a full rebuild gave files identical to the ones already saved.
- **Calibration** against Ontario's published averages, with the one mismatch reported.
- **Figures in the README, memo table and Power BI specification** are compared with the output files
  by tests.
- **Every chart** was rendered and looked at.
- **The commentary checker was tested by breaking correct text** in nine ways, and every live draft was
  read by the assistant against its facts, not only scored.

## Problems found and fixed during review

| Problem | How it was found | Fix |
| --- | --- | --- |
| A visit reason had no triage assumption | The extract refuses unmapped reasons | Added it to `reason_map.csv` |
| The first simulated waits were far too short | Comparison with Ontario Health | Searched the staffing, space and bed settings again |
| "Beds open 3 hours earlier" made admitted patients worse, which looked like a bug | Questioned before reporting | Tested shifts from 6 hours later to 12 earlier; it is a real effect of holding bed numbers fixed, now explained in the memo |
| The commentary checker missed 4 of 11 reversed target results | Breaking correct text on purpose | Fixed the word list |
| The first live run scored 11 of 11, but every draft contained a raw field name and 10 of 11 misnamed the measure, such as "8% of [admitted] patients were sent home within target" | Reading the drafts instead of trusting the score | New checks and clearer instructions, then a second run that included months never used for tuning |
| The first Power BI table showed only its first column | Looking at the page in Power BI Desktop | Removed a setting that hid the other columns |
| Two chart labels were cut off | Looking at the charts | Shorter titles, wider axis |

## What a person must still do

- Read and approve any commentary before it is sent.
- Be able to explain every query, assumption and figure without notes.
