# DON Triage

<!-- badges:start -->
<!-- badges:end -->

Turns WHO Disease Outbreak News (DON) reports into structured records in which **every value is proven by an exact quote from the report**, then drafts a priority for a human analyst to review.

> Demo built from public WHO reports. AI-drafted; requires human review. Not official guidance.

## Why this exists

A surveillance analyst reads outbreak news every week, but the facts (disease, countries, case counts, dates, WHO's risk statement) are buried in free text. A plain summary can quietly invent a number. This tool is built around one rule: **a value is accepted only if the exact words that support it appear in the report**. If WHO did not state a fact, the answer is `not_stated`; the tool never guesses.

## How it works

```mermaid
flowchart TD
  A["WHO Disease Outbreak News API<br/>(public data)"] -->|raw items| B["fetch + cache<br/>code"]
  B -->|HTML sections| C["clean text<br/>code"]
  C -->|report text| D["Agent 1: Extractor<br/>Claude Sonnet 5.5"]
  D -->|draft record + quotes| E{"Agent 2: Verifier<br/>code checks, then Opus 5.5<br/>on flagged fields only"}
  E -->|fail: reasons, retry once| D
  E -->|pass| F["normalize names<br/>code lookup table"]
  F -->|verified record| G["Agent 3: Triage<br/>Claude Sonnet 5.5"]
  G -->|DRAFT priority| J["Briefing writer<br/>Claude Sonnet 5.5, once per run<br/>sees six fields only"]
  J -->|briefing.md| H["Human review<br/>analyst signs off"]
  E -->|fails twice: needs_human| H
  H --> I["records.json + digest + Streamlit app<br/>audit log of every model call"]

  classDef data fill:#dbeafe,stroke:#2563eb,color:#111
  classDef code fill:#e5e7eb,stroke:#6b7280,color:#111
  classDef claude fill:#dcfce7,stroke:#16a34a,color:#111
  classDef human fill:#ffedd5,stroke:#ea580c,color:#111
  classDef guard fill:#ede9fe,stroke:#7c3aed,color:#111
  class A,I data
  class B,C,F code
  class D,G,J claude
  class E guard
  class H human
```

Colors: blue = data, gray = code, green = Claude agent, purple = safeguard, orange = human.

| Agent | Job | Model |
|---|---|---|
| 1. Extractor | Fill a fixed form from one report; each value comes with its exact quote | `claude-sonnet-5-5` |
| 2. Verifier | **Code first**: is each quote really in the text? does each number appear as digits in its quote? Opus judges only the fields code could not settle. A failed record goes back to Agent 1 once, then is marked `needs_human` | code, then `claude-opus-5-5` |
| 3. Triage | Drafts high / medium / low from the *verified* record and an audience profile ([config/country_profile.yaml](config/country_profile.yaml), illustrative). Never runs on unverified records | `claude-sonnet-5-5` |

| 4. Briefing writer | Once per pipeline run (not per record): writes a 3-5 sentence plain-English briefing of counts and gaps from six fields per verified record (never the report text). Uses only those fields, adds no outside facts, makes no recommendations; code then checks the counts it states and retries once | `claude-sonnet-5-5` |

A plain-Python orchestrator ([src/pipeline.py](src/pipeline.py)) runs them in order. Agents have no free-running loops, so the pipeline is predictable and auditable. Every model call is logged (report id, model, token counts, timestamp) to `data/output/audit_log.jsonl`.

## Run it

Requires Python 3.10+.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then paste your key into .env (never commit it)
python smoke_test.py        # proves the API path works
```

```bash
python -m src.fetch --limit 5        # cache 5 newest reports from the public WHO API
python -m src.pipeline --limit 3     # start small, then raise it; also writes data/output/briefing.md
python -m src.briefing               # re-write the briefing from every verified record (one call)
python -m src.digest                 # digest.csv + docs/digest.html
streamlit run app.py                 # browse-mode dashboard (no API key needed)
pytest                               # 69 offline tests, no API calls
```

If the WHO API is unreachable from your network, save reports as JSON in `data/raw/` by hand (same shape as the cached files) and say so here.

## Evaluation

Not run yet. The evaluation compares the tool against a **gold set that the author labels by hand** (labels written by the model under test would be meaningless):

```bash
python -m eval.make_template      # blank CSV sheet + a reading packet for the 25 reports in data/gold/gold_ids.txt
# fill in the sheet by hand (docs/LABELING_GUIDE.md), save as data/gold/gold_labels.csv, then:
python -m eval.csv_to_gold        # checks every row, writes data/gold/gold_labels.json
python -m src.pipeline --gold     # run the tool on exactly those reports (about $1.60)
python -m eval.run_eval           # writes eval/results.md and eval/results.json
python -m scripts.make_badge      # refreshes the badges under the title
```

The 25 reports were chosen from the titles and dates of the 40 newest DONs, without looking at model output. They cover single- and multi-country events, first notifications and updates, outbreak series followed over time, and many different diseases.

Metrics: field accuracy, made-up-number rate, abstention accuracy, quote validity (exact substring), and triage agreement with the author's own priority labels. `who_risk_assessment` and `who_advice` are free text, so they are scored on stated-vs-not-stated only. Results will be pasted here with the gold-set size.

## Design decisions

- **Fixed schema + evidence quote per field**: code can verify a quote with a string search; free text can't be scored.
- **`not_stated` is a valid answer**: without it the model feels pressure to fill every field.
- **Code before the expensive model**: the verifier uses free string checks first and Opus only on flagged items.
- **Extraction and triage are separate**: extraction is exact fact retrieval; triage is judgment and always labelled DRAFT.
- **Human in the loop**: records that fail twice are flagged, not guessed.
- **Browse-mode dashboard**: the Streamlit app only reads saved files and never imports the API library.
- **No `temperature`**: the Claude 5.5 models reject non-default sampling parameters, so reproducibility comes from the schema, the rules and the verifier.

## Limitations

- The verifier proves a quote exists and that numbers appear in it; it cannot prove a *summary* (e.g. `who_advice`) is faithful. Opus judges those only when code flags them.
- Triage depends on an illustrative profile, not a real agency's priorities.
- English reports only; one source (WHO DON).

## Connector (MCP)

A read-only MCP server ([src/mcp_server.py](src/mcp_server.py)) lets Claude query the records directly, e.g. "which events this week are high priority?". It has three tools: `list_events(since_date, priority)`, `get_event(id)` (every value with its quote) and `search_events(query)`. It reads `records.json` only: no writes, no network, no key. Register it with Claude Code from the repo folder:

```bash
claude mcp add don-triage -- "$(pwd)/.venv/bin/python" "$(pwd)/src/mcp_server.py"
```

Then start a new Claude Code session and ask about this week's events.

## Deploy the dashboard (Streamlit Community Cloud)

The app is browse-only: it reads the committed `data/output/records.json`, `data/output/briefing.md` and (after an evaluation) `eval/results.json`, so no API key is needed online.

1. Push the branch you want to show (normally `main`) to GitHub.
2. At share.streamlit.io, choose **Create app**, pick this repo and branch, and set the main file to `app.py`. Under advanced settings, choose the newest Python version offered.
3. Open the link in a private window and click through all three pages.
4. Put the link at the top of this README and on your resume.

## Documents

- [docs/REFERENCE_DESIGN.md](docs/REFERENCE_DESIGN.md): how an agency would run it, with measured cost (about $0.065 a report, about $3 a year at WHO's volume), security, monitoring and a 3-phase rollout
- [docs/TABLETOP.md](docs/TABLETOP.md): a 90-minute tabletop exercise for a team adopting the tool
- [docs/GOVERNANCE.md](docs/GOVERNANCE.md): governance note (draft; items marked `[CHECK]` need the author's confirmation)
- [docs/LABELING_GUIDE.md](docs/LABELING_GUIDE.md): how the gold set is labeled

## AI assistance

The code was written with Claude Code. The author directs the design, tests it and evaluates it.
