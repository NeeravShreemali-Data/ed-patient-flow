"""Write every month's commentary and score the drafts. Also checks the checker, by breaking correct
commentaries in known ways and counting how many of the breaks it catches.

    python -m src.edflow.commentary.evaluate --model template
    python -m src.edflow.commentary.evaluate --model ollama
"""
import argparse
import json
import re
import sqlite3
import time

import pandas as pd

from ..config import DB_PATH, OUT_DIR, ROOT
from .checker import check
from .facts import month_facts, months
from .writer import Claude, Ollama, Template, commentary

FACTS_FILE = ROOT / "evals" / "month_facts.jsonl"
UNSEEN_FILE = ROOT / "evals" / "month_facts_unseen.jsonl"     # another simulated year, never used for tuning
UNSEEN_SEED = 2030


def load_facts(file=FACTS_FILE) -> list[dict]:
    return [json.loads(x) for x in file.read_text().splitlines()]


def write_facts(con, file=FACTS_FILE):
    file.write_text("\n".join(json.dumps(month_facts(con, m)) for m in months(con)[1:]) + "\n")


def write_unseen_facts():
    from ..build_db import build, load_cases, to_raw
    from ..simulate import Params, draw_patients, simulate
    write_facts(build(to_raw(simulate(draw_patients(load_cases(), UNSEEN_SEED), Params(), UNSEEN_SEED)), ":memory:"), UNSEEN_FILE)


def _swap(text, a, b):
    return text.replace(a, "\0").replace(b, a).replace("\0", b)


def breaks(text: str, facts: dict) -> dict:
    """Wrong versions of a correct commentary. Each must be rejected."""
    s = facts["sections"]
    lines = text.splitlines()
    flipped = re.sub(r"\b(better|worse)\b", lambda m: "worse" if m[0] == "better" else "better", text)
    out = {
        "figures swapped between groups": _swap(text, s[0]["within_target"], s[1]["within_target"]),
        "one figure changed": text.replace(s[2]["within_target"], f"{int(s[2]['within_target'][:-1]) + 3}%", 1),
        "direction reversed": flipped,
        "target result reversed": re.sub(r"was (met|missed)", lambda m: "was missed" if m[1] == "met" else "was met", text),
        "section left out": "\n".join(lines[:-1]),
        "cause invented": text + " This was due to flu season.",
        "advice given": text + " The hospital should open more beds.",
        "wrong measure": text.replace("finished within", "were seen within", 1),
        "field name copied": text.replace("The 90% target was missed.", "Meets_target: no.").replace("The 90% target was met.", "Meets_target: yes."),
    }
    return {k: v for k, v in out.items() if v != text}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=["template", "ollama", "claude"], default="template")
    ap.add_argument("--unseen", action="store_true", help="use the year that was never used for tuning")
    args = ap.parse_args()
    if DB_PATH.exists():
        write_facts(sqlite3.connect(DB_PATH))
        write_unseen_facts()
    facts = load_facts(UNSEEN_FILE if args.unseen else FACTS_FILE)
    client = {"template": Template, "ollama": Ollama, "claude": Claude}[args.model]()
    rows = []
    for f in facts:
        t = time.time()
        try:
            r = commentary(client, f)
        except Exception as e:                      # a failed call is a failed month, not a crash
            r = {"text": "", "source": "error", "attempts": 0, "first_problems": [repr(e)[:200]],
                 "first_draft": "", "second_problems": []}
        rows.append({"month": f["month"], "first_draft_ok": not r["first_problems"], "attempts": r["attempts"],
                     "source": r["source"], "seconds": round(time.time() - t, 1),
                     "first_problems": "; ".join(r["first_problems"]), "second_problems": "; ".join(r["second_problems"]),
                     "first_draft": r["first_draft"], "second_draft": r.get("second_draft", ""), "text": r["text"]})
        print(f["month"], r["source"], r["first_problems"], flush=True)
    df = pd.DataFrame(rows)
    tag = re.sub(r"[^a-z0-9]+", "_", client.name.lower()).strip("_") + ("_unseen" if args.unseen else "")
    df.to_csv(OUT_DIR / f"commentary_{tag}.csv", index=False)
    summary = {"model": client.name, "months": len(df), "first_draft_ok": int(df.first_draft_ok.sum()),
               "ok_after_retry": int((df.source == client.name).sum()), "median_seconds": float(df.seconds.median())}
    if args.model == "template":
        tried = {}
        for f in facts:
            for k, bad in breaks(Template().write(f), f).items():
                n = tried.setdefault(k, [0, 0])
                n[0] += 1
                n[1] += bool(check(bad, f))
        summary["checker_catches"] = {k: f"{c} of {n}" for k, (n, c) in tried.items()}
    (OUT_DIR / f"commentary_{tag}_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
