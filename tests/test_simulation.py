"""The simulated year obeys its own rules, reconciles to the source and is repeatable."""
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from src.edflow.build_db import build, load_cases, to_raw
from src.edflow.config import SEED
from src.edflow.extract import load_reason_map
from src.edflow.simulate import Params, _doctors_at, bed_openings, draw_patients, performance, simulate


@pytest.fixture(scope="module")
def cases():
    return load_cases()


@pytest.fixture(scope="module")
def patients(cases):
    return draw_patients(cases)


@pytest.fixture(scope="module")
def visits(patients):
    return simulate(patients)


def test_reason_map_probabilities_add_to_one():
    m = load_reason_map()
    assert np.allclose(m[[f"ctas{i}" for i in range(1, 6)]].sum(axis=1), 1) and m.p_admit.between(0, 1).all()
    assert m.synthea_reason.is_unique


def test_no_case_is_lost_or_invented(cases, visits):
    assert len(visits) == len(cases)
    pd.testing.assert_series_equal(visits.reason.value_counts().sort_index(), cases.reason.value_counts().sort_index())


def test_same_seed_same_year(patients, visits):
    pd.testing.assert_frame_equal(simulate(patients), visits)


def test_stages_happen_in_order(visits):
    s = visits[~visits.lwbs]
    seen = s[s.leave.notna()]
    assert (seen.arrive <= seen.triage).all() and (seen.triage <= seen.pia).all()
    assert (seen.pia < seen.decide).all() and (seen.decide <= seen.leave).all()
    assert visits[visits.lwbs][["pia", "decide"]].isna().all().all()
    assert (visits[visits.lwbs].ctas >= 3).all()
    assert (seen[~seen.admit].decide == seen[~seen.admit].leave).all()


def _peak(start, end):
    ev = np.concatenate([np.c_[start, np.ones(len(start))], np.c_[end, -np.ones(len(end))]])
    return int(np.cumsum(ev[np.lexsort((ev[:, 1], ev[:, 0]))][:, 1]).max())


def test_never_more_patients_than_spaces(visits):
    p, s = Params(), visits[~visits.lwbs & visits.pia.notna()]
    end = s.leave.fillna(np.inf)
    main, fast = ~s.fast_track, s.fast_track
    assert _peak(s.pia[main], end[main]) <= p.spaces and _peak(s.pia[fast], end[fast]) <= p.fast_spaces


def test_fast_track_only_takes_low_urgency_in_opening_hours(visits):
    f = visits[visits.fast_track]
    assert (f.ctas >= 4).all() and (((f.pia // 60) % 24).between(10, 21)).all()


def test_doctor_rota():
    assert [_doctors_at(h * 60, Params()) for h in (0, 7, 8, 13, 21, 22, 23)] == [1, 1, 2, 3, 3, 2, 2]


def test_more_beds_are_the_same_beds_plus_extra():
    a, b = bed_openings(1000, Params()), bed_openings(1000, replace(Params(), bed_supply_ratio=1.2))
    assert len(a) == 1070 and len(b) == 1200
    assert not pd.Series(a).value_counts().sub(pd.Series(b).value_counts(), fill_value=0).gt(0).any()


def test_sql_agrees_with_python(visits):
    con = build(to_raw(visits), ":memory:")
    sql = dict(((g, (m, w)) for g, m, w in con.execute(
        "SELECT patient_group, mean_h, within_target FROM rpt_performance WHERE month = 'ALL'")))
    py = performance(visits)
    for g, k in (("LOW_DISCHARGED", "low"), ("HIGH_DISCHARGED", "high"), ("ADMITTED", "adm")):
        assert sql[g][0] == pytest.approx(py[f"{k}_mean_h"], abs=.001)
        assert sql[g][1] == pytest.approx(py[f"{k}_within"], abs=.001)
    total = con.execute("SELECT COUNT(*), SUM(patient_group = 'STILL_IN_DEPARTMENT') FROM fct_visits").fetchone()
    assert total[0] == len(visits) and total[1] < 30
    assert con.execute("SELECT MAX(ABS(to_triage_min + to_doctor_min + care_min + bed_wait_min - los_min)) "
                       "FROM fct_visits WHERE los_min IS NOT NULL").fetchone()[0] < .05
