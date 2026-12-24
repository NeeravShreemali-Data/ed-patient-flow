# Requirements and KPI definitions

The hospital is fictional. The request below is written for this project, in the form a decision
support analyst would receive it.

## The request

**From:** Emergency department program director

> Each month I see whether we met the provincial length-of-stay targets, but not why we missed them.
> Where in the visit is the time lost, for which patients and at which hours, and what would change
> the result?

| Who | What they need |
| --- | --- |
| Program director | The monthly result, the reason for a miss, and options compared on the same basis |
| Patient flow and bed management | How long admitted patients wait for a bed, and what that does to the waiting room |
| Chief nursing executive | Patients leaving without being seen |
| Decision support | One agreed definition of each measure, reproducible from the data |

## Requirements

1. Report the three Ontario groups against their targets, by month.
2. Split each visit into stages and show which stage is longer when the target is missed.
3. Show results by hour of arrival, day of the week and triage level.
4. Forecast arrivals by hour, scored against a simple baseline.
5. Compare possible changes with today on the same patients, with a margin of error.
6. Draft the monthly commentary from verified figures only, for a person to approve.

## KPI definitions

| Measure | Definition | SQL |
| --- | --- | --- |
| Length of stay | Earlier of registration or triage, until the patient leaves the department. Patients who left without being seen are excluded | `fct_visits.los_min` |
| Low urgency, sent home | CTAS 4-5, not admitted. Target: 9 in 10 within 4 hours | `patient_group = 'LOW_DISCHARGED'` |
| High urgency, sent home | CTAS 1-3, not admitted. Target: 9 in 10 within 8 hours | `patient_group = 'HIGH_DISCHARGED'` |
| Admitted | Any CTAS level, admitted to hospital. Target: 9 in 10 within 8 hours | `patient_group = 'ADMITTED'` |
| Within target | Share of a group's completed visits at or under the target. Exactly 4 or 8 hours counts as within | `rpt_performance.within_target` |
| 90th percentile stay | The shortest stay that at least 90% of visits finished within (nearest rank) | `rpt_performance.p90_h` |
| Wait for a doctor | Triage to first assessment by a doctor | `to_doctor_min` |
| Time to leave after the decision | Decision to admit until the patient leaves the department. Zero for patients sent home | `bed_wait_min` |
| Waiting for a bed at 8 a.m. | Admitted patients still in the department at 8 a.m., counted every day | `rpt_boarders_8am` |
| Left without being seen | Patients who left before a doctor assessed them, as a share of all arrivals | `rpt_month.lwbs_rate` |

A visit belongs to the month, day and hour in which the patient registered. Twenty admitted patients
were still in the department when the simulated year ended; they have no length of stay and are kept
as `STILL_IN_DEPARTMENT`.

Definitions follow [Ontario Health's public reporting](https://ontariohealth.ca/system/reporting/performance/time-spent-in-emergency-departments).
