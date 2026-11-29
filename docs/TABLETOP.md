# Tabletop exercise: a week of outbreak triage with an AI assistant

A 90-minute facilitated exercise for a surveillance team that is adopting DON Triage. The goal is not to show the tool off. It is to practise **when to trust it, when to override it, and what to do when it fails**, before that happens in a real week.

> **EXERCISE MATERIAL.** Injects marked *fictional* are invented for practice and must never be circulated as real information. Everything else uses the team's real dashboard and public WHO reports.

## Who and what

| Role | Plays |
|---|---|
| Facilitator | Runs the clock, reads injects, keeps notes |
| Duty epidemiologist | Triages the week's events in the dashboard |
| Surveillance lead | Signs off the list and the briefing |
| Communications officer | Drafts the internal update from signed-off facts |
| Observer (optional, e.g. IT/security) | Notes where the process or tool slowed people down |

**Materials:** the Streamlit dashboard (Digest page with the briefing, Risk view and evidence highlighting), `config/country_profile.yaml`, a printed copy of the injects below, and a timer.

## Running order (90 minutes)

| Time | Step |
|---|---|
| 0-10 | Purpose and ground rules: the AI drafts, people decide; "not stated" is a valid answer; nothing leaves the room unverified |
| 10-30 | **Inject 1:** a routine week |
| 30-45 | **Inject 2:** a record that needs a human |
| 45-60 | **Inject 3:** the briefing flags a gap |
| 60-75 | **Inject 4:** the tool is unavailable |
| 75-90 | Hot debrief (questions below) and actions |

## Injects

**Inject 1: routine week (real data).** "It's Monday. Here is this week's digest." The epidemiologist opens each event, reads the highlighted evidence in the full report text, and confirms or changes the DRAFT priority.
*Discuss:* Which priorities did you change, and why? Did any rationale use something not visible in the highlighted quotes? How long did it take compared with the usual process?

**Inject 2: needs human (real or fictional).** Pick an event marked `needs_human` from the dashboard. If none exists this week, use this *fictional* card: "The tool could not verify the case count for an event in a neighbouring country; the quote it gave is not in the report."
*Discuss:* Who reads the source? What do we record? What do we tell the lead if we cannot resolve it today?

**Inject 3: a gap in the briefing (real data).** Read the briefing at the top of the Digest page. It names events with a key field `not_stated`.
*Discuss:* Is "deaths not stated" reassuring or worrying for this event? Do we contact anyone, or wait for the next WHO update? How do we word this for leadership without implying a number?

**Inject 4: tool unavailable (fictional).** "The pipeline did not run this week: the API key expired / a report was skipped after a model refusal." Use the audit log or pipeline output to find out what ran.
*Discuss:* What is the manual fallback, and who owns it? How would we know a report was skipped? (Answer: the pipeline prints `SKIPPED`, and the report is retried on the next run.)

**Optional inject 5: two reports disagree (real data).** Open two consecutive updates of the same outbreak (e.g. the Ebola/Bundibugyo series) and compare their totals in the dashboard.
*Discuss:* Which number is current? How does the tool choose, and do we agree?

## Debrief questions

1. Where did you trust the tool too much, and where too little?
2. Which decision took longest, and what information would have sped it up?
3. Did anything the tool said go beyond the WHO text?
4. What should change in the profile (`config/country_profile.yaml`)?
5. What one rule do we add to our standard operating procedure?

## What to record (feeds the rollout's success measures)

- Minutes per event, with and without the tool
- Number of DRAFT priorities changed, and the reasons
- Any fact found in the output that was not in the report (target: zero; log every one)
- Actions agreed, with an owner and date

Run it at the start of the shadow phase and then quarterly (see `docs/REFERENCE_DESIGN.md`, section 8).
