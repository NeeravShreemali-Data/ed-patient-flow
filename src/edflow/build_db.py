"""Simulate the year, load it into SQLite and build the reporting layer."""
import sqlite3

import pandas as pd

from .config import DB_PATH, PERIOD_START, SEED, SEED_DIR, SQL_DIR
from .extract import with_map
from .simulate import Params, draw_patients, simulate


def load_cases() -> pd.DataFrame:
    return with_map(pd.read_csv(SEED_DIR / "ed_cases.csv", keep_default_na=False))


def to_raw(v: pd.DataFrame) -> pd.DataFrame:
    """Minutes since the period start become time stamps, to the second."""
    def ts(col):
        t = PERIOD_START + pd.to_timedelta((v[col] * 60).round(), unit="s")
        return t.dt.strftime("%Y-%m-%d %H:%M:%S").where(v[col].notna(), None)
    return pd.DataFrame({
        "visit_id": range(1, len(v) + 1), "age": v["age"], "sex": v["sex"], "reason": v["reason"],
        "complaint_group": v["complaint_group"], "ctas": v["ctas"], "admit": v["admit"].astype(int),
        "lwbs": v["lwbs"].astype(int), "fast_track": v["fast_track"].astype(int),
        "registered_at": ts("arrive"), "triaged_at": ts("triage"), "assessed_at": ts("pia"),
        "decided_at": ts("decide"), "left_at": ts("leave")})


def build(raw: pd.DataFrame, path=DB_PATH) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    raw.to_sql("raw_visits", con, index=False, if_exists="replace")
    for f in sorted(SQL_DIR.glob("*.sql")):
        con.executescript(f.read_text())
    con.commit()
    return con


def main():
    raw = to_raw(simulate(draw_patients(load_cases(), SEED), Params(), SEED))
    DB_PATH.unlink(missing_ok=True)
    con = build(raw)
    print(f"{len(raw):,} visits loaded into {DB_PATH.name}")
    return con


if __name__ == "__main__":
    main()
