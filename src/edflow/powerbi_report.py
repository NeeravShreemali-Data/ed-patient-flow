"""Write the three report pages as Power BI project files, so the report can be read and compared as text."""
import json
import shutil

from .config import ROOT

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
BLUE, ORANGE, GREEN, TEXT, MUTED = "#257DE0", "#F47230", "#00B894", "#191919", "#666666"
W, H, M = 1280, 720, 24


def lit(v):
    s = ("true" if v else "false") if isinstance(v, bool) else f"{v}D" if isinstance(v, (int, float)) else "'" + v.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def color(c):
    return {"solid": {"color": lit(c)}}


def props(selector=None, **kw):
    return [{"properties": {k: v if isinstance(v, dict) else lit(v) for k, v in kw.items()}, **({"selector": selector} if selector else {})}]


def field(ref, name=None):
    """'table[column]' or 'table.Measure', as Power BI writes it."""
    if ref.endswith("]"):
        t, c = ref[:-1].split("[")
        kind = "Column"
    else:
        t, c = ref.split(".", 1)
        kind = "Measure"
    p = {"field": {kind: {"Expression": {"SourceRef": {"Entity": t}}, "Property": c}}, "queryRef": f"{t}.{c}", "nativeQueryRef": c}
    if name:
        p["displayName"] = name
    if kind == "Column":
        p["active"] = True
    return p


def visual(kind, box, roles, title=None, objects=None, sort=None, alt=None):
    x, y, w, h = box
    q = {"queryState": {r: {"projections": [field(*(f if isinstance(f, tuple) else (f,))) for f in fs]} for r, fs in roles.items()}}
    if kind == "tableEx":                      # in a table, "active" on one column hides all the others
        for p in q["queryState"]["Values"]["projections"]:
            p.pop("active", None)
    if sort:
        q["sortDefinition"] = {"sort": [{"field": field(sort[0])["field"], "direction": sort[1]}], "isDefaultSort": False}
    c = {"title": props(show=True, text=title, fontSize=11, bold=True, fontColor=color(TEXT)) if title else props(show=False),
         "background": props(show=True, color=color("#FFFFFF"), transparency=0),
         "border": props(show=True, color=color("#E5E5E5"), radius=4)}
    if alt:
        c["general"] = props(altText=alt)
    return {"position": {"x": x, "y": y, "z": 0, "width": w, "height": h},
            "visual": {"visualType": kind, "query": q, "objects": objects or {}, "visualContainerObjects": c, "drillFilterOtherVisuals": True}}


def text(box, *runs):
    x, y, w, h = box
    paras = [{"textRuns": [{"value": v, "textStyle": {"fontSize": f"{s}pt", "color": c, **({"fontWeight": "bold"} if b else {})}}]} for v, s, c, b in runs]
    return {"position": {"x": x, "y": y, "z": 0, "width": w, "height": h},
            "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": paras}}]}, "drillFilterOtherVisuals": True}}


def heading(title, sub, w=W - 2 * M):
    return text((M, 12, w, 76), (title, 18, TEXT, True), (sub, 10, MUTED, False))


def cards(items, y=96, h=92, gap=12):
    w = (W - 2 * M - gap * (len(items) - 1)) / len(items)
    return [visual("card", (round(M + i * (w + gap)), y, round(w), h), {"Values": [m]}, title=t,
                   objects={"labels": props(fontSize=24, color=color(TEXT), labelDisplayUnits=1), "categoryLabels": props(show=False)})
            for i, (t, m) in enumerate(items)]


V = "fct_visits."
GROUPS = [(V + "Low Urgency Within 4h", "Low urgency, 4 h", BLUE), (V + "High Urgency Within 8h", "High urgency, 8 h", ORANGE),
          (V + "Admitted Within 8h", "Admitted, 8 h", GREEN)]


def lines(box, axis, title, alt):
    fill = sum((props({"metadata": m}, fill=color(c)) for m, _, c in GROUPS + [(V + "Target 90%", "", MUTED)]), [])
    return visual("lineChart", box, {"Category": [axis], "Y": [(m, n) for m, n, _ in GROUPS] + [(V + "Target 90%", "Target")]}, title=title, alt=alt,
                  objects={"dataPoint": fill, "lineStyles": props(strokeWidth=2, showMarker=False) + props({"metadata": V + "Target 90%"}, lineStyle="dashed", strokeWidth=1),
                           "legend": props(show=True, position="Top"), "valueAxis": props(start=0, end=1, showAxisTitle=False), "categoryAxis": props(showAxisTitle=False)},
                  sort=(axis, "Ascending"))


def scenario_bars(box, measure, title, c):
    return visual("clusteredBarChart", box, {"Category": ["scenario_summary[scenario]"], "Y": [measure]}, title=title,
                  objects={"dataPoint": props(fill=color(c)), "labels": props(show=True, fontSize=10, color=color(TEXT), labelPosition="OutsideEnd"),
                           "valueAxis": props(show=False, start=-7, end=17, gridlineShow=False), "categoryAxis": props(showAxisTitle=False, maxMarginFactor=50)},
                  sort=(measure, "Descending"))


def pages():
    month = visual("slicer", (W - M - 220, 16, 220, 64), {"Values": ["dim_date[Month]"]},
                   objects={"data": props(mode="Dropdown"), "header": props(show=True, text="Month")})
    half = (W - 2 * M - 12) // 2
    third = (W - 2 * M - 24) // 3
    p1 = [heading("Did we meet Ontario's length-of-stay targets?", "Simulated data, fictional hospital. Target: 9 in 10 visits finished within the target time", 980), month,
          *cards([("Low urgency within 4 h", V + "Low Urgency Within 4h"), ("High urgency within 8 h", V + "High Urgency Within 8h"), ("Admitted within 8 h", V + "Admitted Within 8h"),
                  ("Left without being seen", V + "Left Without Being Seen"), ("Waiting for a bed at 8 a.m.", V + "Waiting for Bed at 8am")]),
          lines((M, 200, 740, 496), "dim_date[Month]", "Share of visits within target, by month", "Line chart of the share within target by month for three patient groups"),
          visual("tableEx", (M + 752, 200, W - 2 * M - 752, 170),
                 {"Values": [("dim_group[label]", "Patient group"), (V + "Completed Visits", "Visits"), (V + "Within Target", "Within target"),
                             (V + "Average Stay h", "Avg stay, h"), (V + "90th Percentile Stay h", "90th pct, h")]},
                 title="Results by patient group", objects={"total": props(totals=False), "values": props(fontSize=10), "columnHeaders": props(fontSize=10, wordWrap=True)},
                 sort=(V + "Within Target", "Descending")),
          visual("clusteredColumnChart", (M + 752, 382, W - 2 * M - 752, 314), {"Category": ["dim_date[Month]"], "Y": [V + "Average Wait for Doctor h"]},
                 title="Average wait for a doctor by month, hours", objects={"dataPoint": props(fill=color(BLUE)), "labels": props(show=True, fontSize=9, color=color(TEXT)),
                 "valueAxis": props(show=False, gridlineShow=False), "categoryAxis": props(showAxisTitle=False)}, sort=("dim_date[Month]", "Ascending"))]
    p2 = [heading("When is the department under pressure?", "Simulated data, fictional hospital. Hours are the hour the patient registered", 980), month,
          *cards([("Arrivals per day", V + "Arrivals per Day"), ("Average wait for a doctor, h", V + "Average Wait for Doctor h"), ("Average bed wait, h", V + "Average Bed Wait h"),
                  ("Average stay, h", V + "Average Stay h")]),
          visual("clusteredColumnChart", (M, 200, half, 242), {"Category": ["fct_visits[arrival_hour]"], "Y": [V + "Arrivals per Day"]}, title="Average arrivals in each hour of the day",
                 objects={"dataPoint": props(fill=color(BLUE)), "valueAxis": props(showAxisTitle=False), "categoryAxis": props(showAxisTitle=False, axisType="Categorical")},
                 sort=("fct_visits[arrival_hour]", "Ascending")),
          lines((M + half + 12, 200, half, 242), "fct_visits[arrival_hour]", "Share within target, by hour of arrival", "Line chart of the share within target by hour of arrival"),
          visual("lineChart", (M, 454, W - 2 * M, 242), {"Category": ["dim_date[Date]"], "Y": [V + "Waiting for Bed at 8am"]}, title="Admitted patients waiting for a bed at 8 a.m., each day",
                 objects={"dataPoint": props(fill=color(GREEN)), "lineStyles": props(strokeWidth=2), "valueAxis": props(showAxisTitle=False), "categoryAxis": props(showAxisTitle=False)},
                 sort=("dim_date[Date]", "Ascending"))]
    s = "scenario_summary."
    p3 = [heading("What would help?", "Change in the share within target, percentage points. Each option tested alone against today, on the same simulated patients over 20 years"),
          *[scenario_bars((M + i * (third + 12), 100, third, 430), s + m, t, c) for i, (m, t, c) in enumerate(
              [("Admitted Change", "Admitted, within 8 h", GREEN), ("High Urgency Change", "High urgency, within 8 h", ORANGE), ("Low Urgency Change", "Low urgency, within 4 h", BLUE)])],
          text((M, 544, W - 2 * M, 150), ("How to read this", 12, TEXT, True),
               ("More inpatient beds is the strongest option for admitted patients. A second overnight doctor does the most for low-urgency patients.", 11, TEXT, False),
               ("\"Beds open 3 hours earlier\" looks worse for admitted patients partly because the model keeps the number of beds fixed. It is not a reason to reject the idea.", 11, TEXT, False),
               ("Costs are not included.", 11, TEXT, False))]
    return [("performance", "Monthly performance", p1), ("flow", "Daily flow", p2), ("options", "What would help", p3)]


def files():
    d, rep = SCHEMA + "item/report/definition/", "ed_patient_flow.Report/"
    ps = pages()
    out = {"ed_patient_flow.pbip": {"$schema": SCHEMA + "pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
                                    "artifacts": [{"report": {"path": "ed_patient_flow.Report"}}], "settings": {"enableAutoRecovery": True}},
           rep + "definition.pbir": {"$schema": SCHEMA + "item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
                                     "datasetReference": {"byPath": {"path": "../ed_patient_flow.SemanticModel"}}},
           rep + "definition/version.json": {"$schema": d + "versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
           rep + "definition/report.json": {"$schema": d + "report/2.0.0/schema.json", "themeCollection": {}},
           rep + "definition/pages/pages.json": {"$schema": d + "pagesMetadata/1.0.0/schema.json", "pageOrder": [p[0] for p in ps], "activePageName": ps[0][0]}}
    for pid, name, vs in ps:
        base = f"{rep}definition/pages/{pid}/"
        out[base + "page.json"] = {"$schema": d + "page/2.0.0/schema.json", "name": pid, "displayName": name, "displayOption": "FitToPage", "height": H, "width": W,
                                   "objects": {"background": props(color=color("#F7F7F7"), transparency=0)}}
        for i, v in enumerate(vs):
            vid = f"{pid}_{i:02d}"
            v = json.loads(json.dumps(v))
            v["position"].update(z=i * 1000, tabOrder=i * 1000)
            out[f"{base}visuals/{vid}/visual.json"] = {"$schema": d + "visualContainer/2.0.0/schema.json", "name": vid, **v}
    return out


def write_report():
    root = ROOT / "powerbi"
    shutil.rmtree(root / "ed_patient_flow.Report", ignore_errors=True)
    for f, body in files().items():
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text(json.dumps(body, indent=2) + "\n")
