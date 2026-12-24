"""Writes the monthly commentary. One call, no tools: code looks the facts up, the model only words
them. In the AML project a small model chose tools badly, so here it is given no choice to make."""
import json
import os
import urllib.request

from .checker import check

SYSTEM = """You write the monthly emergency department commentary for a hospital program director.
You are given facts as JSON, one block per section. Write exactly one line per section, in the same
order, starting with the section's label and a colon. Rules:
- Two short sentences per line, in plain English.
- First three sections. Sentence 1: the share that finished their visit within the target time, and
  how it compares with last month, using the word given in "change" and both figures. Sentence 2: say
  "The 90% target was met." or "The 90% target was missed.", as given in "target_result".
- "Waiting for a bed". Sentence 1: how many admitted patients were waiting at 8 a.m. on an average day,
  and how that compares with last month. Sentence 2: the average wait for a doctor and the share of
  patients who left without being seen.
- The target is about finishing the whole visit. Never write "seen within", "sent home within" or
  "admitted within".
- Write normal sentences. Never write a field name from the JSON.
- Copy every figure exactly as given and only from that section's own facts. Never calculate.
- Do not explain causes. Do not give advice. Do not add a title, summary or closing line."""


def _post(url, body, headers=None, timeout=600):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"content-type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


class Claude:
    def __init__(self):
        self.key = os.environ.get("ANTHROPIC_API_KEY")
        if not self.key:
            raise RuntimeError("Set ANTHROPIC_API_KEY to use Claude.")
        self.model = os.environ.get("ED_CLAUDE_MODEL", "claude-sonnet-5-6")
        self.name = f"anthropic:{self.model}"

    def write(self, facts, note=""):
        d = _post("https://api.anthropic.com/v1/messages",
                  {"model": self.model, "max_tokens": 700, "system": SYSTEM,
                   "messages": [{"role": "user", "content": json.dumps(facts, indent=1) + note}]},
                  {"x-api-key": self.key, "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in d["content"])


class Ollama:
    """A local open-weight model, so no figures leave the computer."""

    def __init__(self):
        self.model = os.environ.get("ED_LOCAL_MODEL", "qwen3:4b-instruct")
        self.name = f"ollama:{self.model}"

    def write(self, facts, note=""):
        d = _post("http://localhost:11434/api/chat",
                  {"model": self.model, "stream": False, "options": {"temperature": 0, "num_predict": 700},
                   "messages": [{"role": "system", "content": SYSTEM},
                                {"role": "user", "content": json.dumps(facts, indent=1) + note}]})
        return d["message"]["content"]


class Template:
    """No AI. The bar a model has to clear, and what is used when a model fails twice."""

    name = "template (no AI)"

    def write(self, facts, note=""):
        out = []
        for s in facts["sections"]:
            same = s["change"] == "about the same"
            if "within_target" in s:
                text = f"{s['within_target']} finished within the target time, " + \
                    (f"about the same as last month ({s['last_month']})." if same else
                     f"{s['change']} than last month ({s['last_month']}).") + \
                    (" The 90% target was met." if s["target_result"] == "met" else " The 90% target was missed.")
            else:
                v = s["admitted_patients_waiting_at_8am_on_an_average_day"]
                text = f"{v} admitted patients were waiting at 8 a.m. on an average day, " + \
                    (f"about the same as last month ({s['last_month']})." if same else
                     f"{s['change']} than last month ({s['last_month']}).") + \
                    f" The average wait for a doctor was {s['average_wait_for_a_doctor']} and " \
                    f"{s['left_without_being_seen']} left without being seen."
            out.append(f"{s['label']}: {text}")
        return "\n".join(out)


def commentary(client, facts: dict) -> dict:
    """Write, check, give the model one chance to fix what the checker found, then fall back."""
    first = client.write(facts)
    problems = check(first, facts)
    if not problems:
        return {"text": first, "source": client.name, "attempts": 1, "first_problems": [], "first_draft": first,
                "second_problems": []}
    second = client.write(facts, "\n\nYour last draft was rejected for: " + "; ".join(problems) + ". Write it again.")
    again = check(second, facts)
    if not again:
        return {"text": second, "source": client.name, "attempts": 2, "first_problems": problems,
                "first_draft": first, "second_problems": []}
    return {"text": Template().write(facts), "source": "template after two failed drafts", "attempts": 2,
            "first_problems": problems, "first_draft": first, "second_problems": again, "second_draft": second}
