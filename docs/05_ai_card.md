# AI card: monthly commentary writer

| | |
| --- | --- |
| Purpose | First draft of the monthly performance commentary, for a person to approve |
| Model tested | Qwen3 4B Instruct, open weights, run on a laptop through Ollama, temperature 0 |
| Also supported | Claude through the API. **Not run live yet** |
| Input | One month of already calculated figures (`evals/month_facts.jsonl`). No patient rows |
| Output | Four lines of plain text |
| Not allowed | Explain causes, give advice, calculate, or publish anything |

## How it is controlled

1. **Facts first.** SQL calculates the figures. Code rounds them and decides "better", "worse", "about the
   same", "met" or "missed". The model has no tools and no choice of data. In my AML project a small
   model chose its tools badly, so this design removes that choice.
2. **Checked by section.** A correct figure under the wrong heading is rejected.
3. **One retry**, with the reasons for the rejection. Then the no-AI template is used, and the record says so.
4. **A person approves** every draft.

## What the checker rejects

| Problem | Caught when planted in correct text |
| --- | --- |
| Figures swapped between groups | 22 of 22 |
| One figure changed | 22 of 22 |
| Direction reversed | 22 of 22 |
| Target result reversed | 22 of 22 |
| Section left out | 22 of 22 |
| Cause invented | 22 of 22 |
| Advice given | 22 of 22 |
| Wrong measure ("seen within" instead of "finished within") | 22 of 22 |
| Raw field name copied | 22 of 22 |

## Live results

First drafts that passed, on a GTX 1050 laptop, about 20 seconds each:

| Run | Checker at the time | Final checker |
| --- | --- | --- |
| Run 1, first instructions | 11 of 11 | 0 of 11 |
| Run 2, same 11 months | | 11 of 11 |
| Run 2, 11 months never used for tuning | | 11 of 11 |

Run 1 looked perfect. Reading the drafts showed "Meets_target: no." in every one, and in 10 of 11 a wrong
name for the measure, which changes its meaning: being *seen* within 8 hours is a much easier result than
*finishing* the visit within 8 hours. Run 1 is kept in `outputs/commentary_history/`.

All 22 drafts in run 2 were then read against their facts. No factual error was found. One (May 2026)
left out last month's figures and gave only the direction; the checker does not require them.

## Known limits

- The checker looks for listed words. A wrong statement in words it does not know could pass, which is why
  a person reads every draft.
- 22 months from one simulated department, one model, one fixed format. A good result here does not carry over to free
  writing.
- For this format the template is as informative as the model.

## Accountability

| Decision | Who |
| --- | --- |
| Definitions, targets, figures | Decision support, through tested SQL |
| Wording of the first draft | The model or the template |
| Approving and sending the commentary | A named person in decision support |
| Changing the model, instructions or checker | The analyst, after both 11-month sets are run again and the drafts are read |
