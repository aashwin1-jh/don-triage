# Reference design: running DON Triage at a health agency

How a state or national public health agency could run DON Triage in production. Figures marked **MEASURED** come from this repo's audit log or the WHO feed. Anything marked **ASSUMPTION** must be confirmed with the partner in discovery.

## 1. Users and weekly workflow

| Who | What they do | When |
|---|---|---|
| Duty epidemiologist / surveillance analyst | Reviews the digest, confirms or changes each DRAFT priority, clears the `needs_human` queue | Weekly, plus on demand for urgent reports |
| Surveillance lead | Reads the briefing, signs off the week's list before it is shared | Weekly |
| Communications officer | Uses signed-off facts (with their quotes) for internal updates; never the raw draft | As needed |
| IT / security owner | Holds the API key, runs the pipeline host, reviews the audit log | Monthly |

The tool drafts and a person decides. Nothing leaves the team without human sign-off.

## 2. Components

See the flowchart in the README.

| Component | Runs where | Talks to |
|---|---|---|
| Fetcher (code) | Pipeline host | WHO Disease Outbreak News public API (no key) |
| Extractor, Level 2 verifier, triage, briefing writer (Claude) | Pipeline host | Claude API, using the only API key in the system |
| Verifier Level 1, normalizer (code) | Pipeline host | Nothing |
| Dashboard (Streamlit, browse-only) | Internal web host | Reads saved files only; no key, no API calls |
| MCP connector (read-only) | Analyst's machine or internal host | Reads saved files only |
| Audit log | Pipeline host | Append-only file, one line per model call |

## 3. Data and refresh

- **Source:** WHO Disease Outbreak News. **MEASURED:** 40 reports between 2025-12-24 and 2026-11-24 is **0.84 reports a week (about 43 a year)**.
- **Refresh:** a daily scheduled run is plenty. Already-processed reports are skipped, so a re-run costs nothing. Urgent reports can be run on demand.
- **ASSUMPTION:** the agency may later add other public bulletins. Each new source needs its own fetcher, a labeled gold set and a separate evaluation before use.
- **No personal or patient data** by design. Inputs are public reports, and the records hold only public facts and quotes.

## 4. Where humans approve

1. **`needs_human` queue:** a record that fails verification twice gets no priority. An analyst reads the report and fills the gaps.
2. **Priority sign-off:** every priority is labeled DRAFT until an analyst confirms or changes it.
3. **Briefing release:** the lead reads the briefing before it circulates. Code checks its counts, and a failed check is printed at the top.
4. **Rule changes:** any change to prompts, schema or models requires re-running the evaluation and recording the result.

## 5. Security and access

- **Least privilege:** only the pipeline host holds the API key, kept in the agency's secrets manager and never in code or the dashboard. Analysts get read-only access to the dashboard.
- **Audit log:** every model call records report id, model requested, model that answered, tokens and timestamp. A refusal fallback is visible as `fallback_used`.
- **Prompt-injection hygiene:** report text is treated as data, and prompts tell the model to ignore instructions inside it. The briefing writer never sees report text.
- **ASSUMPTION / CHECK:** data residency and the model provider's retention terms must fit agency policy. Public inputs make this simpler, but procurement will still ask.
- **Key rotation:** rotate quarterly and immediately on any suspected leak (ASSUMPTION: agency standard).

## 6. Monitoring

| Signal | Source | Watch for |
|---|---|---|
| Accuracy | Each month, hand-check 10 random records using `docs/LABELING_GUIDE.md` | A drop against the baseline in `eval/results.md` |
| `needs_human` rate | `records.json` | Rising rate means reports changed shape or prompts drifted |
| Skips and refusals | Pipeline output, audit log | Any repeated skip of the same report |
| Fallback use | Audit log `fallback_used` | Scores no longer attributable to one model |
| Triage agreement | Analyst overrides vs drafts | The draft is often overridden, so revisit the profile or prompt |
| Cost | Audit log tokens | Unexpected jumps (loops, retries) |

## 7. Cost

**Method:** tokens per report × price per model × reports per week, taken from the audit log.

**MEASURED on the first 3 reports (small sample; refresh after the 25-report gold run):**

| Step | Model | Avg tokens in / out per call | Cost for 3 reports |
|---|---|---|---|
| Extract | Sonnet 5.5 | 6,544 / 763 | $0.062 |
| Verify, Level 2 (5 calls) | Opus 5.5 | 5,478 / 62 | $0.116 |
| Triage | Sonnet 5.5 | 1,329 / 317 | $0.017 |
| **Per report** | | | **about $0.065** |
| Briefing, per run | Sonnet 5.5 | | about $0.004 |

At 43 reports a year the model cost is about **$3 a year**, so model spend is not the constraint. Even at ten times the volume it stays under $35 a year. **The real cost is analyst time**, so the success measure is analyst minutes saved per week (see section 8). The biggest cost line is Level 2: it fires mostly on numbers written as words ("three cases"), which a code rule could handle. Moving extraction to Haiku 5.5 is an option once the evaluation shows no accuracy loss.

## 8. Rollout in three phases

| Phase | What happens | Exit criteria (ASSUMPTION: set with the partner) |
|---|---|---|
| 1. Shadow (4 weeks) | Analysts triage as usual; the tool runs alongside them. Disagreements are logged and added to the gold set | Field accuracy and made-up-number rate meet the agreed bar on 25+ labeled reports |
| 2. Assisted (8 weeks) | Analysts start from the tool's drafts and sign off each one. Track minutes per report and override rate | Measurable time saved; no unverified fact released |
| 3. Routine | Weekly run plus briefing; monthly accuracy sampling; quarterly tabletop exercise (`docs/TABLETOP.md`) | Ongoing monitoring per section 6 |

## 9. Adapting to the setting

| | National agency / ministry of health | Field operations / humanitarian setting |
|---|---|---|
| Connectivity | Normal | Low bandwidth: send the static `docs/digest.html` and CSV by email or offline; the briefing is a few hundred bytes |
| Hosting | Agency cloud or on-premises; procurement and security review | Run centrally and send results out; no keys or model calls in the field |
| Language | WHO DON text is English (MEASURED: the source is English) | ASSUMPTION: translated briefings need their own evaluation and human review before use |
| Profile | National priorities and travel links | Camp or district profile: local diseases, vaccination gaps, cross-border movement |

## 10. Questions for discovery

1. Who triages outbreak news today, how long does it take each week, and what do they produce?
2. Which diseases, travel links and vulnerable groups define "relevant" for you? (This becomes the profile.)
3. Who must sign off before anything is shared, and with whom is it shared?
4. What are your rules on cloud services, data residency and AI vendors? Who runs the security review?
5. Which systems should results flow into (email, case management, an emergency operations dashboard)?
6. What would make you stop trusting the tool? (That sets the monitoring thresholds.)
7. Who will own the profile, the gold set and the monthly accuracy check after handover?

## 11. Known limits

The verifier proves quotes exist, not that summaries are faithful. Triage depends on the profile and varies between runs (temperature cannot be fixed on these models), so analysts must sign off on every priority. There is one source, and it is in English.
