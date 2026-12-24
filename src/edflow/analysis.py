"""Results tables: performance, bottleneck, calibration and what-if scenarios."""
import sqlite3
from dataclasses import replace

import numpy as np
import pandas as pd

from .build_db import load_cases
from .config import BENCHMARK, DB_PATH, OUT_DIR, SEED
from .simulate import Params, draw_patients, performance, simulate

BASE = Params()
SCENARIOS = {
    "Today": BASE,
    "Beds open 3 hours earlier in the day": replace(BASE, bed_shift_h=3),
    "Bed handover 1 hour faster": replace(BASE, transfer_mean=BASE.transfer_mean - 60),
    "10% more inpatient beds opening": replace(BASE, bed_supply_ratio=round(BASE.bed_supply_ratio * 1.1, 3)),
    "One more doctor, 1 p.m. to 10 p.m.": replace(BASE, doctors=((0, 1), (8, 2), (13, 4), (22, 2))),
    "A second doctor overnight, midnight to 8 a.m.": replace(BASE, doctors=((0, 2), (8, 2), (13, 3), (22, 2))),
    "Three more treatment spaces": replace(BASE, spaces=BASE.spaces + 3),
}


def scenarios(n_seeds: int = 20) -> pd.DataFrame:
    """Each scenario against today on the same simulated patients and days, over many seeds."""
    cases, rows = load_cases(), []
    for s in range(SEED, SEED + n_seeds):
        pts = draw_patients(cases, s)
        for name, p in SCENARIOS.items():
            rows.append({"scenario": name, "seed": s, **performance(simulate(pts, p, s))})
    return pd.DataFrame(rows)


def summarise(runs: pd.DataFrame) -> pd.DataFrame:
    cols = ["low_within", "high_within", "adm_within", "low_mean_h", "high_mean_h", "adm_mean_h",
            "pia_mean_h", "lwbs_rate"]
    base = runs[runs.scenario == "Today"].set_index("seed")[cols]
    out = []
    for name, g in runs.groupby("scenario", sort=False):
        diff = g.set_index("seed")[cols] - base
        row = {"scenario": name}
        for c in cols:
            row[c] = g[c].mean()
            row[c + "_change"] = diff[c].mean()
            row[c + "_change_se"] = diff[c].std(ddof=1) / np.sqrt(len(diff))
        out.append(row)
    return pd.DataFrame(out)


def crowding(con) -> pd.DataFrame:
    """Wait for a doctor by how many admitted patients were still in the department at triage."""
    v = pd.read_sql("SELECT ctas, disposition, triaged_at, decided_at, left_at, to_doctor_min FROM fct_visits",
                    con, parse_dates=["triaged_at", "decided_at", "left_at"])
    a = v[v.disposition == "ADMITTED"]
    decided, left = np.sort(a.decided_at.to_numpy()), np.sort(a.left_at.dropna().to_numpy())
    t = v.triaged_at.to_numpy()
    v["boarders"] = np.searchsorted(decided, t, side="right") - np.searchsorted(left, t, side="right")
    v["boarders_band"] = pd.cut(v.boarders, [-1, 4, 9, 14, 19, 99], labels=["0-4", "5-9", "10-14", "15-19", "20+"])
    g = v.groupby("boarders_band", observed=True)
    return pd.DataFrame({"visits": g.size(), "mean_wait_h": g.to_doctor_min.mean() / 60,
                         "left_without_being_seen": g.disposition.apply(lambda d: (d == "LWBS").mean())}).reset_index()


def main():
    OUT_DIR.mkdir(exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    q = lambda sql: pd.read_sql(sql, con)
    q("SELECT * FROM rpt_performance").to_csv(OUT_DIR / "performance.csv", index=False)
    q("SELECT * FROM rpt_stage").to_csv(OUT_DIR / "stage_minutes.csv", index=False)
    q("SELECT * FROM rpt_boarders_8am").to_csv(OUT_DIR / "boarders_8am.csv", index=False)
    q("SELECT * FROM rpt_hour").to_csv(OUT_DIR / "by_hour.csv", index=False)
    q("SELECT * FROM rpt_weekday").to_csv(OUT_DIR / "by_weekday.csv", index=False)
    q("SELECT * FROM rpt_ctas").to_csv(OUT_DIR / "by_ctas.csv", index=False)
    q("SELECT * FROM rpt_month").to_csv(OUT_DIR / "by_month.csv", index=False)
    crowding(con).to_csv(OUT_DIR / "crowding.csv", index=False)
    runs = scenarios()
    runs.to_csv(OUT_DIR / "scenario_runs.csv", index=False)
    summarise(runs).to_csv(OUT_DIR / "scenario_summary.csv", index=False)
    today = runs[runs.scenario == "Today"]
    pd.DataFrame([{"measure": k, "ontario": v, "simulated": today[k].mean(),
                   "lowest_seed": today[k].min(), "highest_seed": today[k].max()}
                  for k, v in BENCHMARK.items()]).to_csv(OUT_DIR / "calibration.csv", index=False)


if __name__ == "__main__":
    main()
