# Labeling guide: building the gold set by hand

The gold set is the answer key the tool is scored against. **You write it, from the report text only.** If the model under test wrote the answer key, the score would mean nothing. Budget about 90 minutes for 25 reports (3-4 minutes each).

## The files

| File | What it is |
|---|---|
| `data/gold/labeling_packet.html` | Open in a browser. The full text of all 25 reports, with a checklist at the top. Read from here. |
| `data/gold/gold_labels_template.csv` | Open in Excel, Numbers or Google Sheets. One row per report; `id`, `title` and `url` are filled in for you. |
| `data/gold/gold_ids.txt` | Which reports are in the set. Edit it and re-run `python -m eval.make_template` to change the set. |

## Steps

1. Open the packet and the sheet side by side.
2. For each report, read it and fill in every column from `disease` to `priority`. **Do not open the Streamlit app or `records.json` while labeling.**
3. Save the sheet as CSV named **`data/gold/gold_labels.csv`** (in Excel: File > Save As > "CSV UTF-8").
4. Run `python -m eval.csv_to_gold`. It checks every row and tells you exactly what to fix. Nothing is written until the whole sheet passes.
5. Run the tool on the same reports, then score it:
   ```bash
   python -m src.pipeline --gold            # about $1.60 for 25 reports
   python -m eval.run_eval                  # writes eval/results.md
   python -m scripts.make_badge             # refreshes the README badges
   ```

## Rules for each column

Never leave a cell blank. **Write `not_stated` whenever the report does not state the value.** That is a real answer, and it is the one the tool most needs to get right.

| Column | Write | Notes |
|---|---|---|
| `disease` | The disease or pathogen as the report names it | e.g. `Influenza A(H5N1)`. Spelling variants are matched for you (EVD, Ebola virus disease, ...). |
| `countries` | Countries where cases are reported, separated by `;` | e.g. `Kenya; Nigeria`. Not countries only mentioned for travel or support. |
| `onset_or_notification_date` | When the event began or WHO was notified, as written | e.g. `16 October 2026`. Scored on exact text, so copy the report's wording. |
| `cases_total` | Digits only | Only if the report itself gives a total (confirmed + probable if it says so). **Do not add numbers up yourself.** If it gives only partial counts, write `not_stated`. |
| `deaths_total` | Digits only | Same rule as cases. `0` is a stated value; use it only if the report says zero/no deaths. |
| `event_stage` | `new_event`, `ongoing`, `update`, `closing` or `not_stated` | `update` = it explicitly updates an earlier Disease Outbreak News. `new_event` = first notification. `closing` = declared over. |
| `who_risk_assessment` | WHO's stated risk level(s), briefly, or `not_stated` | Scored only on stated vs not stated, so a short phrase is enough. |
| `who_advice` | A short summary of WHO's advice, or `not_stated` | Same: stated vs not stated. |
| `priority` | `high`, `medium` or `low` | **Your** judgment for the audience in `config/country_profile.yaml` (an illustrative state health department watching measles, avian influenza, mpox, polio and cholera, with travel links to Mexico, Canada, India and the Philippines). |
| `notes` | Optional | Anything ambiguous, e.g. "two different totals in the text; used the later one". Kept in the gold file, ignored by scoring. |

## When a report is ambiguous

- **Two different totals:** use the most recent one the report presents, and say so in `notes`. (The extractor has the same rule.)
- **Numbers in words** ("three cases"): write the digits (`3`).
- **A range or "more than 100":** write `not_stated`; it is not a total.
- **You are unsure:** decide, write why in `notes`, and move on. The mismatch list in `eval/results.md` will show you where you and the tool disagree. Often the cause is an unclear rule, not the model. If you change a rule after seeing results, record that in the README.

## Honesty rules

- Label blind: no tool output while labeling.
- Report the real gold-set size. If you label 20, say 20.
- Keep bad numbers and explain what you learned. Never edit gold labels to match the tool.
