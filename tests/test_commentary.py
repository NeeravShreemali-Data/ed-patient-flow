"""The commentary layer without a model: facts, checker and the retry-then-fall-back loop."""
import pytest

from src.edflow.build_db import build, load_cases, to_raw
from src.edflow.commentary.checker import check
from src.edflow.commentary.evaluate import UNSEEN_FILE, breaks, load_facts
from src.edflow.commentary.facts import direction, month_facts, months
from src.edflow.commentary.writer import Template, commentary
from src.edflow.simulate import draw_patients, simulate

FACTS, UNSEEN = load_facts(), load_facts(UNSEEN_FILE)


class Fake:
    name = "fake"

    def __init__(self, *drafts):
        self.drafts, self.notes = list(drafts), []

    def write(self, facts, note=""):
        self.notes.append(note)
        return self.drafts.pop(0)


@pytest.mark.parametrize("f", FACTS + UNSEEN, ids=lambda f: f["month"])
def test_template_passes_and_every_break_is_caught(f):
    good = Template().write(f)
    assert check(good, f) == []
    broken = breaks(good, f)
    assert len(broken) == 9
    for kind, text in broken.items():
        assert check(text, f), kind


def test_saved_facts_match_a_fresh_build():
    con = build(to_raw(simulate(draw_patients(load_cases()))), ":memory:")
    assert [month_facts(con, m) for m in months(con)[1:]] == FACTS
    with pytest.raises(ValueError):
        month_facts(con, months(con)[0])


@pytest.mark.parametrize("now, before, up_good, expected", [(80, 70, True, "better"), (70, 80, True, "worse"),
                                                            (70, 70, True, "about the same"), (3.0, 5.0, False, "better"),
                                                            (8.9, 8.8, False, "about the same"), (8.8, 8.9, False, "about the same"),
                                                            (9.0, 8.8, False, "worse")])
def test_direction(now, before, up_good, expected):
    assert direction(now, before, up_good, 1 if up_good else .15) == expected


def test_a_second_draft_is_told_what_was_wrong():
    f, good = FACTS[0], Template().write(FACTS[0])
    c = Fake(good + " We should hire staff.", good)
    r = commentary(c, f)
    assert r["attempts"] == 2 and r["source"] == "fake" and "gives advice" in c.notes[1]


def test_two_bad_drafts_fall_back_to_the_template():
    f = FACTS[0]
    r = commentary(Fake("nonsense", "more nonsense"), f)
    assert r["source"].startswith("template") and check(r["text"], f) == []


def test_rise_in_waiting_patients_is_not_an_improvement():
    f = next(x for x in FACTS if x["sections"][3]["change"] == "worse")
    s = f["sections"][3]
    line = (f"{s['admitted_patients_waiting_at_8am_on_an_average_day']} patients were waiting at 8 a.m., "
            f"{{}} from {s['last_month']} last month.")
    base = Template().write(f).splitlines()[:-1]
    assert check("\n".join(base + [f"{s['label']}: " + line.format("an increase")]), f) == []
    assert check("\n".join(base + [f"{s['label']}: " + line.format("an improvement")]), f)


def test_wording_problems_found_by_reading_run_1():
    """Every figure in run 1 was right, and the first checker passed all of it."""
    f, good = FACTS[-1], Template().write(FACTS[-1])
    adm = f["sections"][2]["within_target"]
    for bad in (f"{adm} were sent home within the target time", f"{adm} were seen within 8 hours",
                f"{adm} were admitted within target"):
        assert any("wrong measure" in p for p in check(good.replace(f"{adm} finished within the target time", bad), f)), bad
    assert any("field name" in p for p in check(good.replace("The 90% target was missed.", "Meets_target: no.", 1), f))
    low = f["sections"][0]["within_target"]
    assert check(good.replace(f"{low} finished within the target time", f"{low} were sent home within the target time"), f) == []
    assert any("8 a.m." in p for p in check(good.replace(" at 8 a.m.", ""), f))
