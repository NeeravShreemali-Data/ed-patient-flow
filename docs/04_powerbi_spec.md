# Power BI report

| File | What it is |
| --- | --- |
| `powerbi/ed_patient_flow.pbix` | The finished report, with its data. Open it in Power BI Desktop |
| `powerbi/ed_patient_flow.pbip` | The same report as a project: model (TMDL) and pages (JSON) as text files, written by `src/edflow/powerbi.py` and `powerbi_report.py` |

**To refresh, or to open the project version:** copy the four CSV files in `outputs/powerbi/` to `C:\ed-powerbi`,
open the file and choose **Refresh**. If the first refresh of the project reports a cyclic reference, refresh again;
this happened once in three loads and the second refresh worked.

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
as the DAX measure. Another test checks that every field used on a page exists in the model.

**Checked in Power BI Desktop on 23 December 2026:** every figure shown on the pages matched this table. Visits and
Completed Visits are not shown as cards; the visits by group in the page 1 table add up to 25,373.

## Pages

| Page | What it shows |
| --- | --- |
| Monthly performance | Five cards, within-target share by month against the 90% target, results by patient group, wait for a doctor by month |
| Daily flow | Arrivals and within-target share by hour of arrival, and admitted patients waiting at 8 a.m. each day |
| What would help | Change in the share within target for the six options, by patient group |

## Row-level security

| Role | Sees |
| --- | --- |
| Program Director | Everything |
| Fast Track Lead | Visits treated in the fast track only: 5,163 visits, 79.2% of low-urgency visits within 4 hours |

"Waiting for Bed at 8am" is a department-wide count and is not filtered by the Fast Track Lead role.
Patients who left without being seen were never placed in an area; they are counted under the main
department.

The Fast Track Lead role was tested with **View as**: page 1 showed 5,074 low-urgency visits at 79.2% and 88 admitted
patients at 33.0%, the same as a separate calculation in Python. In the Power BI service, people still have to
be assigned to the roles.
