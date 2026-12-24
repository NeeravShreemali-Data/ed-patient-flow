"""Forecast maths, Power BI files, and figures quoted in the documents."""
import json
import re

import numpy as np
import pandas as pd

from src.edflow.commentary.checker import check
from src.edflow.commentary.evaluate import UNSEEN_FILE, load_facts
from src.edflow.config import OUT_DIR, ROOT, TARGET_MIN
from src.edflow.forecast import hour_of_week_average, hour_times_day, same_hour_last_week

README = (ROOT / "README.md").read_text()


def test_forecasts_recover_a_known_weekly_pattern():
    idx = pd.date_range("2026-01-05", periods=168 * 30, freq="h")
    y = pd.Series((1 + idx.hour) * (1 + .1 * idx.dayofweek), index=idx, dtype=float)
    train, test = y.iloc[:-168], y.iloc[-168:]
    for f in (same_hour_last_week, hour_of_week_average, hour_times_day):
        assert np.allclose(f(train, test.index), test), f.__name__


def test_power_bi_files_match_the_sql_results():
    v = pd.read_csv(OUT_DIR / "powerbi" / "fct_visits.csv")
    p = pd.read_csv(OUT_DIR / "performance.csv").query("month == 'ALL'").set_index("patient_group")
    for g, t in TARGET_MIN.items():
        d = v[v.patient_group == g].los_min.dropna().sort_values()
        assert abs((d <= t).mean() - p.within_target[g]) < 1e-9
        n = len(d)
        assert abs(d.iloc[n - n // 10 - 1] / 60 - p.p90_h[g]) < 1e-6        # same rank as the DAX measure
    assert not any("Users" in f.read_text() for f in (ROOT / "powerbi").rglob("*") if f.suffix in (".tmdl", ".json", ".pbip", ".pbir"))


def test_every_report_field_exists_in_the_model():
    known = set()
    for f in (ROOT / "powerbi" / "ed_patient_flow.SemanticModel" / "definition" / "tables").glob("*.tmdl"):
        t = f.read_text()
        known |= {(f.stem, "Measure", a or b) for a, b in re.findall(r"^\tmeasure (?:'([^']+)'|(\S+)) =", t, re.M)}
        known |= {(f.stem, "Column", a or b) for a, b in re.findall(r"^\tcolumn (?:'([^']+)'|(\S+))", t, re.M)}
    used = set()

    def walk(x):
        if isinstance(x, dict):
            for kind in ("Measure", "Column"):
                if isinstance(x.get(kind), dict) and "Property" in x[kind]:
                    used.add((x[kind]["Expression"]["SourceRef"]["Entity"], kind, x[kind]["Property"]))
            x = list(x.values())
        if isinstance(x, list):
            for y in x:
                walk(y)
    visuals = list((ROOT / "powerbi" / "ed_patient_flow.Report").rglob("visual.json"))
    for f in visuals:
        walk(json.loads(f.read_text()))
    assert len(visuals) == 24 and len(used) > 15 and used <= known, used - known


def test_power_bi_spec_values():
    v = pd.read_csv(OUT_DIR / "powerbi" / "fct_visits.csv")
    done, adm = v[v.los_min.notna()], v[(v.patient_group == "ADMITTED")]
    share = lambda g: f"{done[done.patient_group == g].within_target.mean():.1%}"
    fast = v[v.area == "Fast track"]
    n, los = len(adm), adm.los_min.sort_values()
    want = {"Visits": f"{len(v):,}", "Completed Visits": f"{len(done):,}",
            "Low Urgency Within 4h": share("LOW_DISCHARGED"), "High Urgency Within 8h": share("HIGH_DISCHARGED"),
            "Admitted Within 8h": share("ADMITTED"), "90th Percentile Stay h (Admitted)": f"{los.iloc[n - n // 10 - 1] / 60:.1f}",
            "Average Wait for Doctor h": f"{v.to_doctor_min.mean() / 60:.1f}", "Average Bed Wait h": f"{adm.bed_wait_min.mean() / 60:.1f}",
            "Left Without Being Seen": f"{(v.patient_group == 'LWBS').mean():.1%}",
            "Waiting for Bed at 8am": f"{pd.read_csv(OUT_DIR / 'powerbi' / 'boarders_8am.csv').boarders.mean():.1f}"}
    spec = (ROOT / "docs" / "04_powerbi_spec.md").read_text()
    for k, x in want.items():
        assert f"| {k} | {x} |" in spec, (k, x)
    assert f"{len(fast):,} visits, {fast[fast.patient_group == 'LOW_DISCHARGED'].within_target.mean():.1%}" in spec


def test_memo_table_matches_readme():
    memo = (ROOT / "docs" / "03_findings_memo.md").read_text().replace("**", "")
    for name in pd.read_csv(OUT_DIR / "scenario_summary.csv").scenario[1:]:
        row = next(x for x in README.splitlines() if x.startswith(f"| {name} |"))
        assert row in memo, name


def test_splits_add_up():
    total = pd.read_csv(OUT_DIR / "performance.csv").query("month == 'ALL'").visits.sum()
    for f in ("by_hour", "by_weekday", "by_ctas"):
        assert pd.read_csv(OUT_DIR / f"{f}.csv").visits.sum() == total, f


def test_readme_figures():
    p = pd.read_csv(OUT_DIR / "performance.csv").query("month == 'ALL'").set_index("patient_group")
    c = pd.read_csv(OUT_DIR / "calibration.csv").set_index("measure")
    s = pd.read_csv(OUT_DIR / "scenario_summary.csv").set_index("scenario")
    k = pd.read_csv(OUT_DIR / "crowding.csv")
    st = pd.read_csv(OUT_DIR / "stage_minutes.csv").query("patient_group == 'ADMITTED' and met == 0").iloc[0]
    f = pd.read_csv(OUT_DIR / "forecast_backtest.csv").mae_hour
    want = [f"{len(pd.read_csv(OUT_DIR / 'powerbi' / 'fct_visits.csv')):,}"]
    want += [f"{x:.1%}" for x in p.within_target] + [f"{x:.1f} h" for x in p.p90_h]
    want += [f"{c.simulated['pia_mean_h']:.1f} h", f"{k.mean_wait_h.iloc[0]:.1f} hours", f"{k.mean_wait_h.iloc[-1]:.1f} hours"]
    want += [f"{st.bed_wait_min / 60:.0f} of the {st.los_min / 60:.0f} hours"]
    for name, r in s.drop(index="Today").iterrows():
        want.append(f"| {name} | {r.adm_within_change * 100:+.1f} | {r.high_within_change * 100:+.1f} | {r.low_within_change * 100:+.1f} |")
    want += [f"{f[0]:.2f}", f"{f[2]:.2f}", f"{f[3]:.2f}"]
    for w in want:
        assert w in README, w


def test_test_count_in_readme(request):
    if len({i.fspath for i in request.session.items}) == len(list((ROOT / "tests").glob("test_*.py"))):     # full run only
        assert int(re.search(r"# (\d+) tests", README).group(1)) == len(request.session.items)


def test_live_commentary_figures():
    """Re-check the saved drafts with today's checker; do not trust the saved scores."""
    def passed(csv, facts):
        d = pd.read_csv(OUT_DIR / csv)
        assert list(d.month) == [f["month"] for f in facts]
        return sum(not check(t, f) for t, f in zip(d.first_draft, facts))
    card = (ROOT / "docs" / "05_ai_card.md").read_text()
    n1 = passed("commentary_history/run1_before_fixes.csv", load_facts())
    n2 = passed("commentary_ollama_qwen3_4b_instruct.csv", load_facts())
    n3 = passed("commentary_ollama_qwen3_4b_instruct_unseen.csv", load_facts(UNSEEN_FILE))
    assert f"| Run 1, first instructions | 11 of 11 | {n1} of 11 |" in card
    assert f"| Run 2, same 11 months | | {n2} of 11 |" in card
    assert f"| Run 2, 11 months never used for tuning | | {n3} of 11 |" in card
    assert f"all {n2 + n3} drafts passed" in README
