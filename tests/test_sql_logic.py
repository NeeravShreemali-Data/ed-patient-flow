"""Interval, grouping, target and percentile rules on hand-built visits with known answers."""
import pandas as pd
import pytest

from src.edflow.build_db import build

COLS = ["visit_id", "age", "sex", "reason", "complaint_group", "ctas", "admit", "lwbs", "fast_track",
        "registered_at", "triaged_at", "assessed_at", "decided_at", "left_at"]


def visit(i, ctas, reg, tri, pia, dec, left, admit=0, lwbs=0):
    return (i, 40, "F", "x", "g", ctas, admit, lwbs, 0, reg, tri, pia, dec, left)


def db(rows):
    return build(pd.DataFrame(rows, columns=COLS), ":memory:")


def one(con, sql):
    return con.execute(sql).fetchone()


def test_intervals_across_midnight():
    con = db([visit(1, 3, "2026-01-31 23:30:00", "2026-01-31 23:40:00", "2026-02-01 00:40:00",
                    "2026-02-01 02:40:00", "2026-02-01 02:40:00")])
    assert one(con, "SELECT to_triage_min, to_doctor_min, care_min, bed_wait_min, los_min FROM fct_visits") \
        == (10, 60, 120, 0, 190)
    assert one(con, "SELECT arrival_month, arrival_hour, arrival_dow FROM fct_visits") == ("2026-01", 23, 5)


def test_clock_starts_at_triage_when_it_comes_first():
    con = db([visit(1, 4, "2026-01-05 10:10:00", "2026-01-05 10:00:00", "2026-01-05 11:00:00",
                    "2026-01-05 12:00:00", "2026-01-05 12:00:00")])
    assert one(con, "SELECT los_min FROM fct_visits")[0] == 120


@pytest.mark.parametrize("ctas, admit, group", [(1, 0, "HIGH_DISCHARGED"), (3, 0, "HIGH_DISCHARGED"),
                                                (4, 0, "LOW_DISCHARGED"), (5, 0, "LOW_DISCHARGED"),
                                                (5, 1, "ADMITTED"), (2, 1, "ADMITTED")])
def test_ontario_groups(ctas, admit, group):
    con = db([visit(1, ctas, "2026-01-05 10:00:00", "2026-01-05 10:05:00", "2026-01-05 11:00:00",
                    "2026-01-05 12:00:00", "2026-01-05 13:00:00", admit)])
    assert one(con, "SELECT patient_group FROM fct_visits")[0] == group


def test_left_without_being_seen_and_unfinished_visits_have_no_length_of_stay():
    con = db([visit(1, 4, "2026-01-05 10:00:00", "2026-01-05 10:05:00", None, None, "2026-01-05 15:00:00", lwbs=1),
              visit(2, 2, "2026-01-05 10:00:00", "2026-01-05 10:05:00", "2026-01-05 10:30:00",
                    "2026-01-05 12:00:00", None, 1)])
    assert con.execute("SELECT patient_group, los_min FROM fct_visits ORDER BY visit_id").fetchall() \
        == [("LWBS", None), ("STILL_IN_DEPARTMENT", None)]
    assert con.execute("SELECT * FROM rpt_performance").fetchall() == []


def test_exactly_on_target_counts_as_within():
    rows = [visit(1, 4, "2026-01-05 10:00:00", "2026-01-05 10:05:00", "2026-01-05 11:00:00",
                  "2026-01-05 14:00:00", "2026-01-05 14:00:00"),
            visit(2, 4, "2026-01-05 10:00:00", "2026-01-05 10:05:00", "2026-01-05 11:00:00",
                  "2026-01-05 14:00:01", "2026-01-05 14:00:01")]
    assert one(db(rows), "SELECT visits, within_target FROM rpt_performance WHERE month = 'ALL'") == (2, 0.5)


@pytest.mark.parametrize("n, expected_h", [(10, 9), (11, 10), (1, 1), (20, 18)])
def test_90th_percentile_is_the_nearest_rank(n, expected_h):
    base = pd.Timestamp("2026-01-05")
    rows = []
    for k in range(1, n + 1):
        end = str(base + pd.Timedelta(hours=k))
        rows.append(visit(k, 3, "2026-01-05 00:00:00", "2026-01-05 00:00:00", "2026-01-05 00:30:00", end, end))
    assert one(db(rows), "SELECT p90_h FROM rpt_performance WHERE month = 'ALL'")[0] == pytest.approx(expected_h)


def test_boarders_at_8am():
    con = db([visit(1, 2, "2026-01-05 01:00:00", "2026-01-05 01:05:00", "2026-01-05 02:00:00",
                    "2026-01-05 05:00:00", "2026-01-06 09:00:00", 1),
              visit(2, 2, "2026-01-06 07:00:00", "2026-01-06 07:05:00", "2026-01-06 07:30:00",
                    "2026-01-06 08:30:00", "2026-01-06 12:00:00", 1)])
    assert con.execute("SELECT * FROM rpt_boarders_8am").fetchall() == [("2026-01-05", 1), ("2026-01-06", 1)]
