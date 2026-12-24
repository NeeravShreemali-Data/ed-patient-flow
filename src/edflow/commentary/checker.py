"""Checks a commentary before anyone reads it. Each section is checked against its own facts, so a
correct figure under the wrong heading fails, and so does a word that contradicts the direction."""
import re

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?%?")
UP = re.compile(r"\b(?:rose|risen|increas\w+|higher|up from|grew|climb\w+)\b", re.I)
DOWN = re.compile(r"\b(?:fell|fallen|decreas\w+|lower|down from|drop\w*|declin\w+)\b", re.I)
GOOD = re.compile(r"\b(?:better|improv\w+)\b", re.I)
BAD = re.compile(r"\b(?:worse\w*|deteriorat\w+)\b", re.I)
SAME = re.compile(r"\b(?:unchanged|about the same|stable|steady|no change)\b", re.I)
MET = re.compile(r"\b(?:met|meets|meeting|exceed\w*|achiev\w+|surpass\w+)\b", re.I)
MISSED = re.compile(r"\b(?:missed|misses|below|short of|did not meet|does not meet|not met|not meeting)\b", re.I)
CAUSE = re.compile(r"\b(?:because|due to|caused by|as a result of|driven by|attribut\w+|thanks to|owing to)\b", re.I)
FIELD = re.compile(r"\b[a-z0-9]+(?:_[a-z0-9]+)+\b", re.I)
# The target covers the whole visit. "Seen within 8 hours" is a different and much better result.
WRONG_MEASURE = re.compile(r"\b(?:seen|treated|assessed|admitted)\s+(?:with)?in\b", re.I)
WENT_HOME = re.compile(r"\b(?:sent home|discharged)\s+(?:with)?in\b", re.I)          # wrong for admitted patients only
ADVICE = re.compile(r"\b(?:should|must|recommend\w*|needs? to|consider)\b", re.I)


def split_sections(text: str, labels: list[str]) -> dict:
    found = {}
    pattern = "|".join(re.escape(x) for x in labels)
    parts = re.split(rf"^[\s#*\-]*({pattern})[\s*]*:[\s*]*", text, flags=re.M | re.I)
    for label, body in zip(parts[1::2], parts[2::2]):
        key = next(x for x in labels if x.lower() == label.lower())
        found[key] = (found.get(key, "") + " " + body).strip()
    return found


def _numbers(text):
    return {m.group(0).replace(",", "") for m in NUMBER.finditer(text)}


def check(text: str, facts: dict) -> list[str]:
    """Problems found, in words. An empty list means the commentary may go to a person."""
    labels = [s["label"] for s in facts["sections"]]
    got, problems = split_sections(text, labels), []
    for s in facts["sections"]:
        body = got.get(s["label"])
        if not body:
            problems.append(f"{s['label']}: section missing")
            continue
        clean = body.replace(facts["month"], " ").replace(facts["previous_month"], " ")
        allowed = _numbers(" ".join(str(v) for k, v in s.items() if k != "label"))
        allowed |= {a.rstrip("%") for a in allowed}
        extra = sorted(_numbers(clean) - allowed - {"8"} if s["label"] == "Waiting for a bed"
                       else _numbers(clean) - allowed)
        if extra:
            problems.append(f"{s['label']}: figures not in its facts: {', '.join(extra)}")
        head = s.get("within_target") or s["admitted_patients_waiting_at_8am_on_an_average_day"]
        if head not in clean:
            problems.append(f"{s['label']}: main figure {head} missing")
        up_is_good = "within_target" in s
        ups = bool(UP.search(clean)) if up_is_good else bool(DOWN.search(clean))
        downs = bool(DOWN.search(clean)) if up_is_good else bool(UP.search(clean))
        says_better, says_worse = bool(GOOD.search(clean)) or ups, bool(BAD.search(clean)) or downs
        ch = s["change"]
        if (says_better and ch != "better") or (says_worse and ch != "worse") or (SAME.search(clean) and ch != "about the same"):
            problems.append(f"{s['label']}: wrong direction, it was {ch}")
        elif not (says_better or says_worse or SAME.search(clean)):
            problems.append(f"{s['label']}: does not say how it compares with last month")
        if up_is_good:
            missed = bool(MISSED.search(clean))
            met = bool(MET.search(clean)) and not missed
            if not (met or missed):
                problems.append(f"{s['label']}: does not say whether the target was met")
            elif met != (s["target_result"] == "met"):
                problems.append(f"{s['label']}: wrong about the target")
            wrong = WRONG_MEASURE.search(clean) or (s["label"].startswith("Admitted") and WENT_HOME.search(clean))
            if wrong:
                problems.append(f"{s['label']}: wrong measure, '{wrong.group(0)}' "
                                "is not 'finished their visit within'")
        elif not re.search(r"\b8\s*(?:a\.?m\b|:00)", clean, re.I):
            problems.append(f"{s['label']}: does not say the count is at 8 a.m.")
    if FIELD.search(text):
        problems.append(f"copies a field name: '{FIELD.search(text).group(0)}'")
    if CAUSE.search(text):
        problems.append(f"claims a cause: '{CAUSE.search(text).group(0)}'")
    if ADVICE.search(text):
        problems.append(f"gives advice: '{ADVICE.search(text).group(0)}'")
    return problems
