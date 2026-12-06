# R&D Evidence Agent — project brief

Claude Code reads this file at the start of every session. Keep it up to date.

## What we're building

An AI-assisted system that turns the trail engineers already leave (calendar, tickets, commits, simulation/design-tool job logs, lab bookings) into audit-ready evidence for the Dutch R&D tax credit (WBSO).

The loop: **the agent drafts each engineer's day → the engineer confirms in ~10 seconds → rules check it → finance gets a ledger, a dashboard and an audit pack.**

This is a portfolio project. It runs on a **fictional company** only.

## Ground rules (non-negotiable)

1. **Fictional data only.** No real people, companies or personal data anywhere in the repo. The repo is public.
2. **Secrets never get committed.** Keys live in `.env` only. Keep `.env.example` with empty placeholders. Before every commit, check nothing secret is staged.
3. **Proposes, never surveils.** Use metadata only (titles, times, project tags). Never store message contents, keystrokes or screenshots. Managers see project totals, not minute-by-minute activity.
4. **Never inflate.** The goal is accurate claims, not bigger ones. When unsure, flag for a human; never guess upward.
5. **Every classification is explained.** Each R&D / non-R&D decision cites the rule ID it relied on. Uncertain cases get status `needs_review`.
6. **Facts and maths in code; language and judgement in the model.** Hours, dates, totals and rule checks are deterministic Python. Use an LLM only where rules genuinely can't decide (e.g. classifying a free-text activity).
7. **Keep it simple.** Prefer fewer files, plain Python and readable code over clever abstractions.

## How to work with Zach

- Zach is an operations person, not a software engineer. Explain choices in short, plain English.
- Before any big change (new phase, new dependency, schema change), propose a short plan and wait for OK.
- Work one phase at a time. Each phase ends with its acceptance checks passing.
- Small commits with clear messages. Run tests before committing.
- After each working session, append to `BUILD_LOG.md` (what was built, what broke, what's next) and record design choices in `DECISIONS.md` (decision, options considered, why).

## Tech stack

- Python 3.13, virtual environment in `.venv`, dependencies in `requirements.txt`
- pandas, pydantic, pytest
- Storage: local CSV files for phases 1–2 (DuckDB skipped, see DECISIONS.md); Supabase (Postgres) from phase 3, when Slack and n8n need a shared database
- Dashboard: Streamlit
- LLM: Anthropic API via the `anthropic` package. Model name comes from `.env` (`LLM_MODEL`), default a small, cheap model. Evaluate on samples, not the full dataset, to control cost.
- Later phases: Slack app (confirmations), n8n (nightly schedule), Supabase

## Folder structure

```
data/raw/            generated fictional source data (CSV)
data/truth/          ground-truth answers per person-day
src/generate/        fictional company generator
src/ledger/          drafting, rules, flags, ledger
src/rules/           WBSO rules (rules.yaml + rule engine)
app/                 Streamlit dashboard
tests/               pytest
docs/                DECISIONS.md, BUILD_LOG.md, rules notes
```

## The fictional company

- **Name:** Helio Silicon BV (fictional chip-design startup, Netherlands). Say "fictional" in the README and the dashboard header.
- **People:** 25 staff. 20 R&D engineers across design, verification, compiler/software and packaging; 5 non-R&D (founder/CEO, finance, people/HR, sales, office). Contracted hours per week vary (32–40).
- **WBSO projects (approved):**
  - P1 — Memory interface verification
  - P2 — Compiler for the SIMD processor array
  - P3 — Thermal behaviour of advanced packaging
  - Plus one **non-WBSO** project: P9 — Customer demo preparation
- **Period:** 1 July – 31 December 2026, Dutch working days, Dutch public holidays.
- **Allocation:** each WBSO project has an applied-for number of R&D hours for the period.

### Source data to generate (all metadata)

| Source | Fields |
| --- | --- |
| Calendar events | person, start, end, title, attendees count, project tag (sometimes missing) |
| Tickets | person, ticket id, project, status changes with timestamps, title |
| Commits | person, repo, timestamp, project, message summary (short, generic) |
| Simulation / design-tool jobs | person, job id, project, start, end, tool type |
| Lab bookings | person, lab, start, end, project |
| Leave and sickness | person, date, type (holiday, sick, public holiday) |

### Ground truth

For every person-day: true R&D hours per project, true non-R&D hours, and a short reason. This is the answer key for scoring.

### Planted traps (about 5% of person-days, with a known count of each)

- R&D hours drafted on a holiday or sick day
- Non-R&D meetings tagged as R&D (hiring interviews, all-hands, sales demos, training)
- Work on P9 (non-WBSO) mixed into R&D days
- Missing days: no confirmation within 10 working days
- Duplicate events double-counting time
- Daily total exceeding contracted hours
- Weekend activity with no evidence

## Starter WBSO rules — VERIFY EACH against the RVO manual

Every rule must eventually cite the manual section it comes from. Until verified, mark `verified: false` in `rules.yaml`.

| ID | Rule (starter wording) | Type |
| --- | --- | --- |
| R1 | Record actual R&D hours per person, per project, per day | Record-keeping |
| R2 | Record hours within 10 working days | Timeliness |
| R3 | R&D hours must be consistent with leave and sickness records | Reconciliation |
| R4 | Only hours on approved WBSO projects count | Scope |
| R5 | Qualifying: technical development or research work within an approved project | Qualification |
| R6 | Non-qualifying examples: general management, hiring, sales, admin, generic training | Qualification |
| R7 | Total R&D hours per person-day cannot exceed hours actually worked | Sanity |
| R8 | Realised hours are reported to RVO by 31 March of the following year | Reporting |

## Phases and acceptance checks

1. **Fictional company generator.** Deterministic (fixed random seed). Writes CSVs to `data/raw/` and ground truth to `data/truth/`. Prints a summary (people, days, events, traps by type). Tests confirm every trap type exists with its expected count.
2. **Ledger, rules and dashboard.** Draft hours per person-day per project from the signals (rules first, no LLM yet). Apply rules R1–R7 and raise flags. Score drafts against ground truth: % of person-days within 0.5 hours, and traps caught. Streamlit dashboard: hours vs allocation by project, flags list, person-day drill-down showing the evidence behind each line.
3. **Confirmation loop.** Move storage to Supabase. Nightly n8n workflow posts each engineer's draft to Slack with Confirm / Adjust buttons. Confirmed days update the ledger. Nudges before the 10-working-day deadline.
4. **Reconciliation.** Match confirmed hours to an HR-system leave export; flag conflicts.
5. **Rules lookup with citations.** Retrieval over the RVO manual text; classifications cite the paragraph used; uncertain cases go to `needs_review`.
6. **Evaluation.** 30–50 labelled test cases including ones that must be refused or flagged. A single command prints the scorecard. Re-run after every change.
7. **Packs.** Per-project audit pack and a works-council consent pack (what is collected, why, who sees what, retention).

## Definition of done for the portfolio

- README explaining the problem, the design principles and the scorecard numbers
- Demo video (about 2 minutes)
- DECISIONS.md and BUILD_LOG.md that read as a clear story
