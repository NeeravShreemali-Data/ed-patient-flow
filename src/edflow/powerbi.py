"""Export the Power BI tables and write the model as a TMDL script (paste into TMDL view, Apply)."""
import sqlite3

import pandas as pd

from .config import DB_PATH, OUT_DIR, ROOT

FOLDER = r"C:\ed-powerbi"
T = "\t"
MTYPE = {"int64": "Int64.Type", "double": "type number", "string": "type text", "dateTime": "type date"}
DATES = {"arrival_date", "day"}
_g = lambda expr, g: f'CALCULATE ( {expr}, fct_visits[patient_group] = "{g}" )'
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
    ("Waiting for Bed at 8am", "AVERAGE ( boarders_8am[boarders] )", "0.0", "Admitted patients still in the department at 8 a.m., average per day"),
]


def _type(d, c):
    s = str(d[c].dtype)
    return "dateTime" if c in DATES else "int64" if "int" in s or c == "within_target" else "double" if "float" in s else "string"


def table(name, measures=()):
    d = pd.read_csv(OUT_DIR / "powerbi" / f"{name}.csv")
    cols = [(c, _type(d, c)) for c in d.columns]
    out = [f"{T}table {name}"]
    for m, e, f, desc in measures:
        out += [f"{T*2}/// {desc}", f"{T*2}measure '{m}' = {e}", f"{T*3}formatString: {f}", ""]
    for c, t in cols:
        out += [f"{T*2}column {c}", f"{T*3}dataType: {t}"] + \
               ([f"{T*3}formatString: yyyy-mm-dd"] if t == "dateTime" else []) + \
               [f"{T*3}summarizeBy: none", f"{T*3}sourceColumn: {c}", ""]
    types = ", ".join('{"%s", %s}' % (c, MTYPE[t]) for c, t in cols)
    return "\n".join(out + [
        f"{T*2}partition {name} = m", f"{T*3}mode: import", f"{T*3}source =", f"{T*5}let",
        f'{T*6}Source = Csv.Document(File.Contents("{FOLDER}\\{name}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),',
        f"{T*6}Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),",
        f'{T*6}Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")', f"{T*5}in", f"{T*6}Typed", ""])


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
    pd.read_csv(OUT_DIR / "scenario_summary.csv").to_csv(out / "scenario_summary.csv", index=False)
    parts = ["createOrReplace", "", table("fct_visits", MEASURES), table("boarders_8am"), table("dim_group"), table("scenario_summary"),
             "\n".join([f"{T}table dim_date", f"{T*2}column Date", f"{T*3}dataType: dateTime", f"{T*3}formatString: yyyy-mm-dd",
                        f"{T*3}isNameInferred", f"{T*3}sourceColumn: [Date]", "", f"{T*2}partition dim_date = calculated",
                        f"{T*3}mode: import", f"{T*3}source = CALENDAR ( DATE ( 2025, 10, 1 ), DATE ( 2026, 9, 30 ) )", ""]),
             "\n".join(f"{T}relationship {n}\n{T*2}fromColumn: {a}\n{T*2}toColumn: {b}\n" for n, a, b in [
                 ("rel_visit_date", "fct_visits.arrival_date", "dim_date.Date"), ("rel_board_date", "boarders_8am.day", "dim_date.Date"),
                 ("rel_visit_group", "fct_visits.patient_group", "dim_group.patient_group")]),
             f"{T}role 'Fast Track Lead'\n{T*2}modelPermission: read\n\n{T*2}tablePermission fct_visits = fct_visits[area] = \"Fast track\"\n",
             f"{T}role 'Program Director'\n{T*2}modelPermission: read\n"]
    (ROOT / "powerbi").mkdir(exist_ok=True)
    (ROOT / "powerbi" / "model.tmdl").write_text("\n".join(parts))


if __name__ == "__main__":
    main()
