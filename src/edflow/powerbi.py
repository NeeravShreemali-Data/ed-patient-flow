"""Export the Power BI tables and write the model as a Power BI project (TMDL files)."""
import json
import shutil
import sqlite3

import pandas as pd

from .config import DB_PATH, OUT_DIR, ROOT
from .powerbi_report import write_report

FOLDER = r"C:\ed-powerbi"
T = "\t"
MTYPE = {"int64": "Int64.Type", "double": "type number", "string": "type text", "dateTime": "type date"}
DATES = {"arrival_date", "day"}
_g = lambda expr, g: f'CALCULATE ( {expr}, fct_visits[patient_group] = "{g}" )'
SCENARIO_MEASURES = [(f"{n} Change", f"SUM ( scenario_summary[{c}] )", "+0.0;-0.0;0.0", "Change in the share within target, percentage points")
                     for n, c in [("Admitted", "admitted_points"), ("High Urgency", "high_urgency_points"), ("Low Urgency", "low_urgency_points")]]
MEASURES = [
    ("Visits", "COUNTROWS ( fct_visits )", "#,0", "All arrivals, including patients who left without being seen"),
    ("Completed Visits", "COUNT ( fct_visits[los_min] )", "#,0", "Visits with a length of stay"),
    ("Within Target", "DIVIDE ( SUM ( fct_visits[within_target] ), [Completed Visits] )", "0.0%", "Share finished within the Ontario target for the patient's group"),
    ("Average Stay h", "DIVIDE ( AVERAGE ( fct_visits[los_min] ), 60 )", "0.0", "Average hours in the department"),
    ("90th Percentile Stay h", "VAR done = FILTER ( fct_visits, NOT ISBLANK ( fct_visits[los_min] ) ) VAR n = COUNTROWS ( done ) RETURN DIVIDE ( MAXX ( TOPN ( n - INT ( n / 10 ), done, fct_visits[los_min], ASC ), fct_visits[los_min] ), 60 )", "0.0", "Shortest stay that at least 90% of visits finished within (nearest rank, same as the SQL)"),
    ("Average Wait for Doctor h", "DIVIDE ( AVERAGE ( fct_visits[to_doctor_min] ), 60 )", "0.0", "Triage to first assessment"),
    ("Average Bed Wait h", "DIVIDE ( CALCULATE ( AVERAGE ( fct_visits[bed_wait_min] ), fct_visits[patient_group] = \"ADMITTED\" ), 60 )", "0.0", "Decision to admit until leaving the department"),
    ("Left Without Being Seen", 'DIVIDE ( CALCULATE ( [Visits], fct_visits[patient_group] = "LWBS" ), [Visits] )', "0.0%", "Share of arrivals"),
    ("Low Urgency Within 4h", _g("[Within Target]", "LOW_DISCHARGED"), "0.0%", "CTAS 4-5, sent home"),
    ("High Urgency Within 8h", _g("[Within Target]", "HIGH_DISCHARGED"), "0.0%", "CTAS 1-3, sent home"),
    ("Admitted Within 8h", _g("[Within Target]", "ADMITTED"), "0.0%", "All admitted patients"),
    ("Arrivals per Day", "DIVIDE ( [Visits], COUNTROWS ( dim_date ) )", "0.0", "Average arrivals per calendar day in the selected period"),
    ("Target 90%", "0.9", "0%", "Ontario's goal: 9 in 10 visits within the target time"),
    ("Waiting for Bed at 8am", "AVERAGE ( boarders_8am[boarders] )", "0.0", "Admitted patients still in the department at 8 a.m., average per day"),
]


def _type(d, c):
    s = str(d[c].dtype)
    return "dateTime" if c in DATES else "int64" if "int" in s or c == "within_target" else "double" if "float" in s else "string"


def table(name, measures=()):
    d = pd.read_csv(OUT_DIR / "powerbi" / f"{name}.csv")
    cols = [(c, _type(d, c)) for c in d.columns]
    out = [f"table {name}", ""]
    for m, e, f, desc in measures:
        out += [f"{T}/// {desc}", f"{T}measure '{m}' = {e}", f"{T*2}formatString: {f}", ""]
    for c, t in cols:
        out += [f"{T}column {c}", f"{T*2}dataType: {t}"] + \
               ([f"{T*2}formatString: yyyy-mm-dd"] if t == "dateTime" else []) + \
               [f"{T*2}summarizeBy: none", f"{T*2}sourceColumn: {c}", ""]
    types = ", ".join('{"%s", %s}' % (c, MTYPE[t]) for c, t in cols)
    return "\n".join(out + [
        f"{T}partition {name} = m", f"{T*2}mode: import", f"{T*2}source =", f"{T*4}let",
        f'{T*5}Source = Csv.Document(File.Contents("{FOLDER}\\{name}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        f"{T*5}Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'{T*5}Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")', f"{T*4}in", f"{T*5}Typed", ""])


DIM_DATE = """table dim_date

\tcolumn Date
\t\tdataType: dateTime
\t\tformatString: yyyy-mm-dd
\t\tsummarizeBy: none
\t\tisNameInferred
\t\tsourceColumn: [Date]

\tcolumn 'Month Start' = DATE ( YEAR ( dim_date[Date] ), MONTH ( dim_date[Date] ), 1 )
\t\tdataType: dateTime
\t\tformatString: yyyy-mm-dd
\t\tsummarizeBy: none

\tcolumn Month = FORMAT ( dim_date[Date], "mmm yyyy" )
\t\tdataType: string
\t\tsummarizeBy: none
\t\tsortByColumn: 'Month Start'

\tpartition dim_date = calculated
\t\tmode: import
\t\tsource = CALENDAR ( DATE ( 2025, 10, 1 ), DATE ( 2026, 9, 30 ) )
"""
RELATIONSHIPS = [("rel_visit_date", "fct_visits.arrival_date", "dim_date.Date"), ("rel_board_date", "boarders_8am.day", "dim_date.Date"),
                 ("rel_visit_group", "fct_visits.patient_group", "dim_group.patient_group")]


def write_model():
    root = ROOT / "powerbi" / "ed_patient_flow.SemanticModel"
    shutil.rmtree(root, ignore_errors=True)
    tables = {"fct_visits": table("fct_visits", MEASURES), "boarders_8am": table("boarders_8am"), "dim_group": table("dim_group"),
              "scenario_summary": table("scenario_summary", SCENARIO_MEASURES), "dim_date": DIM_DATE}
    roles = {"Fast Track Lead": f"role 'Fast Track Lead'\n{T}modelPermission: read\n\n{T}tablePermission fct_visits = fct_visits[area] = \"Fast track\"\n",
             "Program Director": f"role 'Program Director'\n{T}modelPermission: read\n"}
    files = {"definition.pbism": json.dumps({"$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                             "version": "4.2", "settings": {}}, indent=2),
             "definition/database.tmdl": f"database\n{T}compatibilityLevel: 1600\n",
             "definition/model.tmdl": f"model Model\n{T}culture: en-US\n{T}defaultPowerBIDataSourceVersion: powerBI_V3\n{T}sourceQueryCulture: en-US\n\n"
                                      f"{T}annotation __PBI_TimeIntelligenceEnabled = 0\n\n" + "\n".join(f"ref table {t}" for t in tables) + "\n\n"
                                      + "\n".join(f"ref role '{r}'" for r in roles) + "\n",
             "definition/relationships.tmdl": "\n".join(f"relationship {n}\n{T}fromColumn: {a}\n{T}toColumn: {b}\n" for n, a, b in RELATIONSHIPS),
             **{f"definition/tables/{t}.tmdl": x for t, x in tables.items()}, **{f"definition/roles/{r}.tmdl": x for r, x in roles.items()}}
    for f, text in files.items():
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text(text)


def main():
    con, out = sqlite3.connect(DB_PATH), OUT_DIR / "powerbi"
    out.mkdir(parents=True, exist_ok=True)
    v = pd.read_sql("""SELECT visit_id, arrival_date, arrival_hour, ctas, complaint_group, v.patient_group,
        CASE fast_track WHEN 1 THEN 'Fast track' ELSE 'Main department' END AS area, disposition,
        to_doctor_min, care_min, bed_wait_min, los_min, los_min <= target_min AS within_target
        FROM fct_visits v LEFT JOIN dim_target t USING (patient_group)""", con)
    v["within_target"] = v["within_target"].astype("Int64")
    v.to_csv(out / "fct_visits.csv", index=False)
    pd.read_sql("SELECT * FROM rpt_boarders_8am", con).to_csv(out / "boarders_8am.csv", index=False)
    pd.concat([pd.read_sql("SELECT patient_group, label FROM dim_target", con),
               pd.DataFrame({"patient_group": ["LWBS", "STILL_IN_DEPARTMENT"],
                             "label": ["Left without being seen", "Still in department at year end"]})]).to_csv(
        out / "dim_group.csv", index=False)
    sc = pd.read_csv(OUT_DIR / "scenario_summary.csv").query("scenario != 'Today'")
    pd.DataFrame({"scenario": sc.scenario.replace({"A second doctor overnight, midnight to 8 a.m.": "Second doctor, midnight to 8 a.m."}), "admitted_points": sc.adm_within_change * 100,
                  "high_urgency_points": sc.high_within_change * 100, "low_urgency_points": sc.low_within_change * 100}).to_csv(
        out / "scenario_summary.csv", index=False)
    write_model()
    write_report()


if __name__ == "__main__":
    main()
