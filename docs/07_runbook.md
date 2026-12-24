# Runbook

## Rebuild everything

```bash
pip install -r requirements.txt
python run_pipeline.py        # about 2 minutes
python -m pytest
```

`run_pipeline.py` runs, in order: build the database, forecast, analysis and scenarios, template
commentary, Power BI files, charts. The simulation is seeded, so a rebuild gives the same files.

## Write the monthly commentary

```bash
python -m src.edflow.commentary.evaluate --model template   # no AI
python -m src.edflow.commentary.evaluate --model ollama     # local model, needs Ollama running
ANTHROPIC_API_KEY=... python -m src.edflow.commentary.evaluate --model claude
```

The drafts are in `outputs/commentary_*.csv`, column `text`. `source` says who wrote each one. A person
reads and approves every draft before it is sent.

## Check before publishing a month

1. All tests pass.
2. Visits by group, plus patients who left and patients still in the department, add up to arrivals.
3. The Power BI cards match `docs/04_powerbi_spec.md`.
4. Every line of the commentary has been read against the performance table.

## If something fails

| Message | Meaning | What to do |
| --- | --- | --- |
| `Reasons missing from reason_map.csv` | Synthea produced a visit reason that has no assumption | Add a row with a complaint group, five triage chances that add up to 1, and an admission chance |
| `emergency encounters have no patient record` | The two Synthea files are from different runs | Export both again from one run |
| `No earlier month to compare` | Commentary was requested for the first month | Start from the second month |
| `Set ANTHROPIC_API_KEY to use Claude` | No key in the environment | Set it in your own terminal; never save it in a file in this repository |
| `source` is `template after two failed drafts` | The model failed the checker twice | Read `first_problems` and `second_problems`; the template text is safe to use |
