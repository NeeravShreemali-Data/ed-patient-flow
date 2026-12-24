"""Discrete-event simulation of one fictional emergency department.

Synthea says WHO came and WHY (age, sex, reason). It does not say how urgent they were or what
happened inside the visit. This module adds that, and nothing here is real hospital data.

How a visit works
1. Arrive (time drawn from an hour-of-day, day-of-week pattern) and register.
2. Triage by one nurse, which sets the CTAS level.
3. Wait for a treatment space AND a doctor. Sicker patients go first. While the fast track is
   open, CTAS 4-5 patients can use its own spaces and clinician.
4. First assessment by the doctor (physician initial assessment, PIA).
5. Tests and treatment, ending in a decision: home or admit.
6. Admitted patients keep their treatment space until an inpatient bed opens. This is what links
   a full hospital to a slow waiting room.
Patients who wait past their patience leave without being seen (LWBS).

Every random input is drawn before the run, one row per patient, so two scenarios with the same
seed see the same patients and differ only in what was changed.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd

from .config import PERIOD_END, PERIOD_START, SEED

# Relative arrivals by hour of day (quiet overnight, late-morning peak, long evening shoulder).
HOUR_WEIGHT = np.array([.45, .36, .31, .28, .27, .30, .42, .65, .98, 1.30, 1.50, 1.52,
                        1.46, 1.42, 1.40, 1.40, 1.42, 1.44, 1.42, 1.36, 1.22, 1.04, .82, .62])
DOW_WEIGHT = np.array([1.10, 1.02, .99, .98, .98, .95, .98])      # Monday first
# When inpatient beds open: discharges happen in the afternoon, fewer at weekends.
BED_HOUR = np.array([.1, .1, .1, .1, .1, .1, .1, .2, .4, .8, 1.4, 2.0,
                     2.6, 3.0, 3.2, 3.0, 2.6, 2.0, 1.4, 1.0, .7, .4, .2, .1])
BED_DOW = np.array([1.05, 1.12, 1.12, 1.12, 1.15, .75, .69])


@dataclass(frozen=True)
class Params:
    spaces: int = 23                 # main treatment spaces
    fast_spaces: int = 3             # fast-track spaces
    fast_open: tuple = (10, 22)
    doctors: tuple = ((0, 1), (8, 2), (13, 3), (22, 2))     # (from hour, doctors)
    assess_mean: float = 41          # doctor minutes per patient, main area
    fast_assess_mean: float = 31
    care_median: dict = field(default_factory=lambda: {1: 165, 2: 160, 3: 121, 4: 58, 5: 37})
    care_sigma: float = 0.62
    admit_care_factor: float = 1.35
    patience_median: float = 600     # minutes before leaving, CTAS 3-5 only
    bed_supply_ratio: float = 1.07   # inpatient beds opening per admission needed
    bed_shelf: int = 5               # empty beds the hospital can hold for the ED
    transfer_mean: float = 150       # cleaning, handover and moving upstairs once a bed opens
    bed_shift_h: float = 0           # what-if: beds open this many hours earlier


def draw_patients(cases: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    """Give every case an arrival time, a CTAS level, a disposition and its random numbers."""
    rng = np.random.default_rng(seed)
    n = len(cases)
    hours = pd.date_range(PERIOD_START, PERIOD_END, freq="h", inclusive="left")
    w = HOUR_WEIGHT[hours.hour] * DOW_WEIGHT[hours.dayofweek]
    slot = rng.choice(len(hours), size=n, p=w / w.sum())
    minute = slot * 60 + rng.integers(0, 60, n)
    d = cases.iloc[rng.permutation(n)].reset_index(drop=True)
    d["arrive"] = np.sort(minute)
    p = d[["ctas1", "ctas2", "ctas3", "ctas4", "ctas5"]].to_numpy()
    d["ctas"] = 1 + (rng.random(n)[:, None] > np.cumsum(p, axis=1)[:, :4]).sum(axis=1)
    # Admission depends on the reason, urgency and age.
    mult = d["ctas"].map({1: 3.0, 2: 1.7, 3: .9, 4: .25, 5: .08}).to_numpy() * \
        np.select([d["age"] >= 75, d["age"] >= 60, d["age"] < 18], [1.8, 1.3, .6], 1.0)
    d["admit"] = rng.random(n) < np.clip(d["p_admit"].to_numpy() * mult, 0, .95)
    d["u_register"] = 2 + rng.exponential(3, n)
    d["u_triage"] = 3 + rng.exponential(4, n)
    d["u_assess"] = rng.gamma(4, 1 / 4, n)
    d["z_care"] = rng.standard_normal(n)
    d["z_patience"] = rng.standard_normal(n)
    d["u_transfer"] = rng.gamma(3, 1 / 3, n)
    return d


def bed_openings(n_admit: int, params: Params, seed: int = SEED) -> np.ndarray:
    """Minutes at which an inpatient bed opens for the ED."""
    rng = np.random.default_rng(seed + 1)
    hours = pd.date_range(PERIOD_START, PERIOD_END, freq="h", inclusive="left")
    w = BED_HOUR[hours.hour] * BED_DOW[hours.dayofweek]
    # Draw one long list and keep a prefix, so more supply means the same beds plus extra ones.
    pool = rng.choice(len(hours), size=n_admit * 3, p=w / w.sum()) * 60 + rng.integers(0, 60, n_admit * 3)
    return np.sort(pool[: int(round(n_admit * params.bed_supply_ratio))] - params.bed_shift_h * 60)


def _doctors_at(minute: float, params: Params) -> int:
    h = (minute // 60) % 24
    return [k for start, k in params.doctors if start <= h][-1]


def simulate(patients: pd.DataFrame, params: Params = Params(), seed: int = SEED) -> pd.DataFrame:
    """Run the department and return one row per visit with its time stamps in minutes."""
    p = patients
    n = len(p)
    arrive = p["arrive"].to_numpy(float)
    ctas = p["ctas"].to_numpy(int)
    admit = p["admit"].to_numpy(bool)
    care = np.array([params.care_median[c] for c in ctas]) * np.exp(params.care_sigma * p["z_care"].to_numpy())
    care = np.clip(np.where(admit, care * params.admit_care_factor, care), 10, 1200)
    patience = np.where(ctas >= 3, params.patience_median * np.exp(.55 * p["z_patience"].to_numpy()), np.inf)
    u_assess, u_transfer = p["u_assess"].to_numpy(), p["u_transfer"].to_numpy()

    triage = np.empty(n)
    free = 0.0
    for i in range(n):                               # one triage nurse, first come first served
        start = max(arrive[i] + p["u_register"].iat[i], free)
        triage[i] = start
        free = start + p["u_triage"].iat[i]
    ready = triage + p["u_triage"].to_numpy()

    pia, decide, leave = np.full(n, np.nan), np.full(n, np.nan), np.full(n, np.nan)
    lwbs, fast = np.zeros(n, bool), np.zeros(n, bool)
    ev: list = []                                    # (time, order, kind, patient)
    order = 0

    def push(t, kind, i=-1):
        nonlocal order
        order += 1
        heapq.heappush(ev, (t, order, kind, i))

    for i in range(n):
        push(ready[i], "ready", i)
        if np.isfinite(patience[i]):
            push(ready[i] + patience[i], "quit", i)
    for b in bed_openings(int(admit.sum()), params, seed):
        push(float(b), "bed")
    days = (PERIOD_END - PERIOD_START).days
    for d in range(days + 3):                        # wake up when staffing or the fast track changes
        for h in sorted({s for s, _ in params.doctors} | set(params.fast_open)):
            push(d * 1440 + h * 60, "shift")

    waiting: list = []
    started, gone = np.zeros(n, bool), np.zeros(n, bool)
    spaces, busy_doc, fast_free, busy_fast = params.spaces, 0, params.fast_spaces, 0
    boarders: list = []
    shelf = 0

    def fast_is_open(t):
        return params.fast_open[0] <= (t // 60) % 24 < params.fast_open[1]

    def start_visits(t):
        nonlocal spaces, busy_doc, fast_free, busy_fast
        while waiting and (waiting[0][2] in dead or started[waiting[0][2]]):
            heapq.heappop(waiting)
        if fast_is_open(t) and busy_fast < 1 and fast_free > 0:
            low = [w for w in waiting if w[0] >= 4 and w[2] not in dead and not started[w[2]]]
            if low:
                i = min(low)[2]
                started[i] = fast[i] = True
                fast_free -= 1
                busy_fast += 1
                pia[i] = t
                push(t + params.fast_assess_mean * u_assess[i], "fastdoc", i)
        while waiting and spaces > 0 and busy_doc < _doctors_at(t, params):
            _, _, i = heapq.heappop(waiting)
            if i in dead or started[i]:
                continue
            started[i] = True
            spaces -= 1
            busy_doc += 1
            pia[i] = t
            push(t + params.assess_mean * u_assess[i], "doc", i)

    dead: set = set()

    def board(t, i):
        push(t + params.transfer_mean * u_transfer[i], "gone", i)

    while ev:
        t, _, kind, i = heapq.heappop(ev)
        if kind == "ready":
            heapq.heappush(waiting, (ctas[i], ready[i], i))
        elif kind == "quit":
            if not started[i]:
                dead.add(i)
                lwbs[i], leave[i] = True, t
        elif kind in ("doc", "fastdoc"):
            if kind == "doc":
                busy_doc -= 1
            else:
                busy_fast -= 1
            push(t + care[i], "decide", i)
        elif kind == "decide":
            decide[i] = t
            if admit[i]:
                if shelf > 0:
                    shelf -= 1
                    board(t, i)
                else:
                    boarders.append(i)
            else:
                push(t, "gone", i)
        elif kind == "bed":
            if boarders:
                board(t, boarders.pop(0))
            elif shelf < params.bed_shelf:
                shelf += 1
        elif kind == "gone":
            gone[i] = True
            leave[i] = t
            if fast[i]:
                fast_free += 1
            else:
                spaces += 1
        start_visits(t)

    out = p.drop(columns=[c for c in p if c.startswith(("u_", "z_", "ctas1", "ctas2", "ctas3", "ctas4", "ctas5"))
                          and c != "ctas"] + ["p_admit"]).copy()
    out["triage"], out["pia"], out["decide"], out["leave"] = triage, pia, decide, leave
    out["lwbs"], out["fast_track"] = lwbs, fast
    # Visits still in the department when the simulated year's beds run out have no end time.
    return out


def performance(v: pd.DataFrame) -> dict:
    """The Ontario Health measures, for calibration only. The reported figures come from SQL."""
    d = v[~v["lwbs"] & v["leave"].notna()]
    los = (d["leave"] - d[["arrive", "triage"]].min(axis=1)) / 60
    low, high, adm = ~d["admit"] & (d["ctas"] >= 4), ~d["admit"] & (d["ctas"] <= 3), d["admit"]
    return {
        "pia_mean_h": ((d["pia"] - d["triage"]) / 60).mean(),
        "low_mean_h": los[low].mean(), "low_within": (los[low] <= 4).mean(),
        "high_mean_h": los[high].mean(), "high_within": (los[high] <= 8).mean(),
        "adm_mean_h": los[adm].mean(), "adm_within": (los[adm] <= 8).mean(),
        "lwbs_rate": v["lwbs"].mean(), "admit_rate": d["admit"].mean(),
        "high_share": (d["ctas"] <= 3).mean(), "low_p90_h": los[low].quantile(.9),
        "high_p90_h": los[high].quantile(.9), "adm_p90_h": los[adm].quantile(.9),
        "adm_median_h": los[adm].median(), "visits_per_day": len(v) / 365,
    }


__all__ = ["Params", "draw_patients", "bed_openings", "simulate", "performance", "replace"]
