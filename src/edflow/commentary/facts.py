"""The verified facts for one month, already worded and rounded. The writer sees nothing else."""
import sqlite3

GROUPS = [("LOW_DISCHARGED", "Low urgency, sent home", "4"), ("HIGH_DISCHARGED", "High urgency, sent home", "8"),
          ("ADMITTED", "Admitted to hospital", "8")]


def months(con) -> list[str]:
    return [r[0] for r in con.execute("SELECT month FROM rpt_month ORDER BY month")]


def direction(now: float, before: float, higher_is_better: bool, tolerance: float) -> str:
    """Compared as published (rounded), so the words can never contradict the printed figures."""
    if abs(now - before) < tolerance:
        return "about the same"
    return "better" if (now > before) == higher_is_better else "worse"


def month_facts(con: sqlite3.Connection, month: str) -> dict:
    ms = months(con)
    if month not in ms or ms.index(month) == 0:
        raise ValueError(f"No earlier month to compare {month} with")
    prev = ms[ms.index(month) - 1]
    sections = []
    for code, label, hours in GROUPS:
        get = lambda m: con.execute("SELECT visits, within_target, p90_h FROM rpt_performance "
                                    "WHERE month = ? AND patient_group = ?", (m, code)).fetchone()
        (n, w, p90), (_, w0, _) = get(month), get(prev)
        now, before = round(w * 100), round(w0 * 100)
        sections.append({"label": label, "visits": f"{n:,}", "within_target": f"{now}%",
                         "last_month": f"{before}%", "target": f"90% within {hours} hours",
                         "target_result": "met" if now >= 90 else "missed",
                         "nine_in_ten_done_within": f"{p90:.1f} hours",
                         "change": direction(now, before, True, 1)})
    b, b0 = (con.execute("SELECT boarders_8am, lwbs_rate, to_doctor_h FROM rpt_month WHERE month = ?",
                         (m,)).fetchone() for m in (month, prev))
    r = lambda x: round(x, 1)
    sections.append({"label": "Waiting for a bed", "admitted_patients_waiting_at_8am_on_an_average_day": f"{b[0]:.1f}",
                     "last_month": f"{b0[0]:.1f}", "average_wait_for_a_doctor": f"{b[2]:.1f} hours",
                     "left_without_being_seen": f"{b[1] * 100:.1f}%",
                     "change": direction(r(b[0]), r(b0[0]), False, .15)})       # 0.1 of a patient is no change
    return {"month": month, "previous_month": prev, "sections": sections}
