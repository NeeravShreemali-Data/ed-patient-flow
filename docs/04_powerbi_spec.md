# Power BI specification

The model is written as a TMDL script, `powerbi/model.tmdl`. **Report pages: not built yet.**

## Load the model

1. Copy the four CSV files in `outputs/powerbi/` to `C:\ed-powerbi`.
2. In Power BI Desktop, open a blank report, go to **TMDL view**, paste `powerbi/model.tmdl` and
   choose **Apply**.
3. Choose **Refresh now** and compare the cards with the table below.

## Expected values, no filters

| Measure | Expected |
| --- | --- |
| Visits | 26,728 |
| Completed Visits | 25,373 |
| Low Urgency Within 4h | 78.5% |
| High Urgency Within 8h | 90.4% |
| Admitted Within 8h | 25.3% |
| 90th Percentile Stay h (Admitted) | 43.6 |
| Average Wait for Doctor h | 1.1 |
| Average Bed Wait h | 14.9 |
| Left Without Being Seen | 5.0% |
| Waiting for Bed at 8am | 7.1 |

`tests/test_outputs.py` checks these values against the CSV files, using the same nearest-rank rule
as the DAX measure.

## Pages

1. **Monthly performance:** the three target cards, a line of within-target share by month with the
   90% target, and the 90th percentile stay by group.
2. **Daily flow:** arrivals and within-target share by hour of arrival, and patients waiting for a bed
   at 8 a.m. by day.
3. **What would help:** the scenario table and bar chart.

## Row-level security

| Role | Sees |
| --- | --- |
| Program Director | Everything |
| Fast Track Lead | Visits treated in the fast track only: 5,163 visits, 79.2% of low-urgency visits within 4 hours |

"Waiting for Bed at 8am" is a department-wide count and is not filtered by the Fast Track Lead role.
Patients who left without being seen were never placed in an area; they are counted under the main
department.
