# Governance note (DRAFT)

Written from the code in `src/`. Items marked **[CHECK]** are things the author must confirm or decide before publishing.

## Purpose and intended users
Helps a surveillance analyst scan WHO Disease Outbreak News faster by extracting source-quoted facts and drafting a priority. It supports a human; it does not replace one.

## Data
- **Source:** WHO's public Disease Outbreak News API only. No patient data, no personal data, no employer or client data.
- **Stored locally:** `data/raw/` (cached WHO text, git-ignored), `data/output/records.json` (extracted facts + quotes), `data/output/audit_log.jsonl` (report id, model, token counts, timestamp; no report text, no key).
- **Sent to the model:** the cleaned text of one WHO report per call, plus (for triage) the verified record and a short illustrative profile.
- **Retention:** nothing is deleted automatically. **[CHECK]** decide a retention rule and whether `records.json` is committed.

## What the AI does and does not do
- **Does:** fill a fixed form (Agent 1), judge flagged fields (Agent 2, Level 2), draft a priority (Agent 3), and once per run write a short counts-and-gaps briefing from six fields of the verified records (Agent 4; it never sees report text, adds no outside facts, makes no recommendations; code checks its counts and the file is flagged if they are wrong).
- **Does not:** decide anything, send anything to anyone, take actions, browse, or run on unverified records (triage is skipped for `needs_human`). The dashboard never calls the API. The MCP connector is read-only: it reads `records.json` and nothing else, with no network access and no key.

## Human oversight
Every priority is labelled "DRAFT for human review". Records that fail verification twice are flagged `needs_human` and shown with the reasons. **[CHECK]** the "reviewed by" sign-off step is a process, not yet a feature of the app.

## Accuracy and evaluation
Not yet evaluated. Results will be in `eval/results.md` once the author has hand-labeled a gold set. **[CHECK]** add the real numbers and gold-set size here.

## Known limitations and failure modes
- A quote can be real yet not support the value (caught only when code flags it, then judged by a model).
- Summary fields (`who_risk_assessment`, `who_advice`) cannot be fully verified by string search.
- Disease/country normalization uses a small lookup table; unknown names are passed through and logged, not guessed.
- Triage depends on an illustrative profile, not a real agency's priorities.
- Safety classifiers may decline outbreak text; the pipeline skips such a report and retries it on the next run. **[CHECK]** server-side refusal fallback is enabled in `src/config.py` and switches the model for that request; confirm this is acceptable.

## Security
- API key is read from `.env` / environment, never written to code, logs or the dashboard. `.env` is git-ignored.
- Report text is treated as data: prompts tell the model to ignore instructions inside it.
- Dashboard is read-only over saved files. **[CHECK]** confirm hosting settings before deploying publicly.

## Misuse and what is not supported
Not for clinical decisions, official public-health guidance, or autonomous action. Not for patient-level or non-public data.

## Disclaimer
Demo built from public WHO reports. AI-drafted; requires human review. Not official guidance.

## AI assistance disclosure
Built with Claude Code. **[CHECK]** state accurately what the author designed, labeled and tested.
