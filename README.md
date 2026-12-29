# Emergency Department Patient Flow: Where the Time Goes and What Would Help

Ontario hospitals are measured on how long emergency patients stay. This project builds the monthly
report behind those targets, finds which stage of the visit causes the misses, tests six possible
changes on the same patients, and drafts the monthly commentary with an AI writer whose every line is
checked by code.

> **Simulated data, fictional hospital.** Patients come from Synthea; everything that happens inside a
> visit is simulated by this project and calibrated to Ontario's published results. It shows the
> method, not any real hospital's performance, and is not clinical advice.

![Wait for a doctor by number of admitted patients waiting for a bed](images/crowding.png)

## Results

26,728 simulated visits, October 2025 to September 2026.

| Group | Ontario target | Within target | 90th percentile stay |
| --- | --- | --- | --- |
| Low urgency, sent home | 90% in 4 h | 78.5% | 5.8 h |
| High urgency, sent home | 90% in 8 h | 90.4% | 7.9 h |
| Admitted to hospital | 90% in 8 h | 25.3% | 43.6 h |

- **Admitted patients miss the target because of beds, not care.** Those who miss it spend 19 of the 25 hours
  waiting to leave after the decision to admit.
- **A full hospital slows the waiting room.** With 0-4 admitted patients waiting for a bed, a new
  arrival waits 0.6 hours for a doctor on average; with 20 or more, 5.1 hours.
- **Low-urgency patients miss it overnight.** 46% of those arriving in the hour after midnight finish
  in time, against 88% at 6 p.m.

### What would help

Change in the share within target, in percentage points. Each option was tested alone, on the same
patients, over 20 simulated years.

| Option | Admitted | High urgency | Low urgency |
| --- | --- | --- | --- |
| 10% more inpatient beds opening | +11.1 | +3.0 | +4.3 |
| Bed handover 1 hour faster | +4.9 | +0.4 | +0.4 |
| One more doctor, 1 p.m. to 10 p.m. | +0.6 | +0.5 | +2.9 |
| A second doctor overnight, midnight to 8 a.m. | -0.1 | +0.4 | +4.7 |
| Three more treatment spaces | -1.1 | +1.2 | +1.4 |
| Beds open 3 hours earlier in the day | -2.4 | +0.5 | +0.3 |

Extra treatment spaces help patients who go home but not admitted patients, who still wait for the same
beds. The last row is partly a model limit, explained in the [findings memo](docs/03_findings_memo.md).

![What-if results](images/scenarios.png)

![Within target by hour of arrival](images/by_hour.png)

### Power BI report

![Monthly performance page](images/powerbi/01_monthly_performance.png)

![Daily flow page](images/powerbi/02_daily_flow.png)

[The third page](images/powerbi/03_what_would_help.png) compares the six options.

## What is built

| Layer | What it does | Where |
| --- | --- | --- |
| Patients | 26,728 emergency visits (age, sex, reason) from Synthea | `src/edflow/extract.py`, `data/` |
| Simulation | Triage, waiting, treatment, admission and bed queue, event by event, seeded | `src/edflow/simulate.py` |
| SQL model | One row per visit with every interval, Ontario's three groups, 90th percentile, 8 a.m. bed queue; window functions | `sql/` |
| Analysis | Stage, hour, weekday and triage-level results; six what-if scenarios with margins of error | `src/edflow/analysis.py` |
| Arrivals forecast | Hourly arrivals, tested on 24 weeks in six blocks, each unseen by the methods | `src/edflow/forecast.py` |
| AI commentary | Drafts the monthly text; code checks it, allows one retry, then falls back to a template | `src/edflow/commentary/` |
| Power BI | Three-page report: 17 DAX measures, row-level security roles. Pages and model are also saved as text files, so changes can be reviewed | `powerbi/`, `docs/04_powerbi_spec.md` |

**Forecast:** the average error is 1.37 arrivals an hour, against 1.89 for "same hour last week". Because
the arrivals are simulated, the best possible error is known: 1.37. A more complex model could not do better on
this data.

## The AI commentary writer

The writer turns each month's verified figures into four short lines for the program director.

- **Code looks up the facts; the model only words them.** One call, no tools, no database access.
- **Every line is checked against its own section's facts:** figures, direction, target result, the name
  of the measure, invented causes, advice. One retry, then a no-AI template takes over.
- **The checker is tested too.** Correct text is broken in nine ways across 22 months, and every break is
  caught.
- **It runs on a local model** (Qwen3 4B Instruct through Ollama), so no figures leave the computer.

**A perfect score was wrong, and reading the drafts showed it.** The first live run passed 11 of 11. But every
draft had copied a raw field name, and most misnamed the measure: one said 8% of *admitted* patients
"were sent home within target". I added checks for these, which fail all 11, and rewrote the instructions. In
the second run all 22 drafts passed on the first try, including 11 months never used for tuning.

**Is the AI needed here?** For a report this fixed, not really: the template says the same things and
never fails. The useful part is the method for checking AI text before anyone relies on it. A person
still approves every draft. Details are in the [AI card](docs/05_ai_card.md).

## Run it

```bash
pip install -r requirements.txt
python run_pipeline.py        # about 2 minutes, no API key needed
python -m pytest              # 67 tests
```

The Synthea output is not in this repository; the cleaned list of visits is. To make it again, see
[data/README.md](data/README.md).

## Documents

| Document | What it covers |
| --- | --- |
| [Requirements and KPIs](docs/01_requirements_and_kpis.md) | The request, and one definition for each measure |
| [Simulation design](docs/02_simulation_design.md) | What is real, synthetic or assumed; calibration against Ontario |
| [Findings memo](docs/03_findings_memo.md) | The answer for the program director |
| [Power BI report](docs/04_powerbi_spec.md) | Pages, expected values, security roles |
| [AI card](docs/05_ai_card.md) | What the writer may do, how it is checked, live results |
| [AI usage log](docs/06_ai_usage_log.md) | What the AI coding assistant did and how it was checked |
| [Runbook](docs/07_runbook.md) | How to run it, and what to do when it fails |

## Limits

- The patients are based on Massachusetts, and ten years of their visits are treated as one year.
- Triage levels, admission chances, staffing and treatment times are this project's assumptions.
- The simulated wait for a doctor averages 1.1 h, shorter than Ontario's 1.7 h. The other six
  measures are close.
- The link between the bed queue and the waiting room is built into the simulation. The project shows
  how to measure it, not that it is true of a real hospital.
- Obstetric visits are left out. Costs are not included in the options.

## Sources

- [Ontario Health: Time Spent in Emergency Departments](https://ontariohealth.ca/system/reporting/performance/time-spent-in-emergency-departments),
  January 2026 results and definitions.
- [Synthea](https://github.com/synthetichealth/synthea), Apache 2.0.

Built with an AI coding assistant; what it did and how the work was checked is in
[docs/06_ai_usage_log.md](docs/06_ai_usage_log.md).

---

**Neerav Shreemali** · [Portfolio](https://neerav-shreemali.pages.dev/) · [LinkedIn](https://www.linkedin.com/in/neerav-shreemali-75333b152/) · [GitHub](https://github.com/NeeravShreemali-Data)
