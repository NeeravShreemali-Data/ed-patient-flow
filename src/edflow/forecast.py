"""Forecast arrivals per hour and score it on weeks the methods never saw.

Because arrivals are simulated, the true average for every hour is known. That gives something a
real hospital never has: the lowest error any forecast could reach, since what is left is chance.
"""
import sqlite3

import numpy as np
import pandas as pd

from .config import DB_PATH, OUT_DIR, PERIOD_END, PERIOD_START
from .simulate import DOW_WEIGHT, HOUR_WEIGHT

HOLDOUT_WEEKS, FOLDS, HISTORY_WEEKS = 4, 6, 26


def hourly(con) -> pd.Series:
    t = pd.to_datetime(pd.read_sql("SELECT registered_at FROM fct_visits", con)["registered_at"])
    idx = pd.date_range(PERIOD_START, PERIOD_END, freq="h", inclusive="left")
    return t.dt.floor("h").value_counts().reindex(idx, fill_value=0).sort_index()


def _how(i):
    return i.dayofweek * 24 + i.hour


def same_hour_last_week(train, future):
    last = train.iloc[-168:]
    return last.groupby(_how(last.index)).mean().reindex(_how(future)).to_numpy()


def hour_of_week_average(train, future):
    h = train.iloc[-HISTORY_WEEKS * 168:]
    return h.groupby(_how(h.index)).mean().reindex(_how(future)).to_numpy()


def hour_times_day(train, future):
    """Average for the hour multiplied by how busy that weekday is: 31 numbers instead of 168."""
    h = train.iloc[-HISTORY_WEEKS * 168:]
    hour, day = h.groupby(h.index.hour).mean(), h.groupby(h.index.dayofweek).mean() / h.mean()
    return hour.reindex(future.hour).to_numpy() * day.reindex(future.dayofweek).to_numpy()


METHODS = {"Same hour last week (baseline)": same_hour_last_week,
           "Average for the hour of the week": hour_of_week_average,
           "Hour x day of week": hour_times_day}


def _per_shift(a):
    return np.asarray(a).reshape(-1, 8).sum(axis=1)


def backtest(y: pd.Series) -> pd.DataFrame:
    w = pd.Series(HOUR_WEIGHT[y.index.hour] * DOW_WEIGHT[y.index.dayofweek], index=y.index)
    truth = w / w.sum() * y.sum()
    rows = []
    for k in range(FOLDS):
        end = len(y) - k * HOLDOUT_WEEKS * 168
        train, test = y.iloc[:end - HOLDOUT_WEEKS * 168], y.iloc[end - HOLDOUT_WEEKS * 168:end]
        preds = {n: f(train, test.index) for n, f in METHODS.items()}
        preds["Best possible (true averages, known only in a simulation)"] = truth.loc[test.index].to_numpy()
        for n, p in preds.items():
            rows.append({"method": n, "fold": k, "mae_hour": np.abs(test - p).mean(),
                         "mae_8h": np.abs(_per_shift(test) - _per_shift(p)).mean(),
                         "bias_hour": (p - test).mean()})
    return pd.DataFrame(rows)


def main():
    y = hourly(sqlite3.connect(DB_PATH))
    b = backtest(y)
    s = b.groupby("method", sort=False)[["mae_hour", "mae_8h", "bias_hour"]].mean().reset_index()
    s.to_csv(OUT_DIR / "forecast_backtest.csv", index=False)
    nxt = pd.date_range(PERIOD_END, periods=168, freq="h")
    pd.DataFrame({"hour": nxt, "expected_arrivals": hour_times_day(y, nxt)}).to_csv(
        OUT_DIR / "forecast_next_week.csv", index=False)
    print(s.round(3).to_string())


if __name__ == "__main__":
    main()
