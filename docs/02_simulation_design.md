# Simulation design and assumptions

No public Canadian dataset has the time stamps inside an emergency visit, so this project simulates
them. Read this before trusting any figure.

## What is real, what is synthetic, what is assumed

| Part | Source |
| --- | --- |
| Targets and the January 2026 provincial results | Real, published by Ontario Health |
| Who came and why (age, sex, reason) | Synthetic, from Synthea |
| Chance of each triage level and of admission, by reason | **This project's assumption** (`data/seeds/reason_map.csv`), not clinical data |
| Arrival pattern, staffing, spaces, treatment times, patience, bed supply | **This project's assumption** (`src/edflow/simulate.py`) |

## The patients

Synthea generated a Massachusetts population of 12,000. Their emergency visits over
ten years, 26,728 after leaving out obstetric visits, are treated as one year at one department
(about 73 a day). Synthea's own visit times are not used.

## How a visit runs

1. Patients arrive on an hour-of-day and day-of-week pattern, busiest late morning and on Mondays.
2. One nurse triages in order of arrival.
3. A patient needs a treatment space **and** a doctor. Sicker patients go first. From 10 a.m. to
   10 p.m., CTAS 4-5 patients can also use a three-space fast track with its own clinician.
4. After assessment and care, the patient goes home or is admitted.
5. **An admitted patient keeps the treatment space until an inpatient bed opens and the handover is
   done.** This one rule links a full hospital to a slow waiting room.
6. CTAS 3-5 patients who run out of patience leave without being seen.

Doctors on shift: 1 from midnight, 2 from 8 a.m., 3 from 1 p.m., 2 from 10 p.m. Main treatment
spaces: 23.

## Calibration

The settings were searched until the department looked like Ontario's January 2026 averages.

| Measure | Ontario, Jan 2026 | Simulated (mean of 20 seeds) | Range over seeds |
| --- | --- | --- | --- |
| Low urgency: average stay | 3.0 h | 3.2 h | 3.0-3.3 |
| Low urgency: within 4 h | 77% | 79% | 77-81 |
| High urgency: average stay | 4.5 h | 4.6 h | 4.4-4.7 |
| High urgency: within 8 h | 89% | 91% | 89-93 |
| Admitted: average stay | 20.3 h | 21.3 h | 18.9-22.7 |
| Admitted: within 8 h | 26% | 23% | 19-25 |
| Average wait for a doctor | 1.7 h | **1.1 h** | 0.9-1.2 |

**The wait for a doctor is too short** compared with the province. No setting tried matched it together
with the other six, so it is reported as a known mismatch.

The calibration uses the same seven figures it is compared with. It shows the simulation is
plausible, not that it is validated.

## What this means for the results

- **The causes are built in.** The simulation says that waiting inpatients block treatment spaces, so
  finding that they slow the waiting room is not a discovery about real hospitals. The project shows
  how to find, measure and explain it.
- **Month-to-month changes are chance.** The simulation has no seasons. Bed supply is only 7% above
  need, so the queue for beds drifts up and down by itself. September 2026 is the worst month for
  this reason alone.
- **Bed supply is fixed in every scenario** except the one that changes it. See the findings memo
  for how this affects the "beds open earlier" result.
- Figures quoted for "the year" use seed 2026. Scenario results use 20 seeds.
