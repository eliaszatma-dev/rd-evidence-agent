# Phase prompts for Claude Code

Paste one prompt per session. Start a fresh session for each phase. Check the acceptance results yourself before moving on.

---

## Prompt 0 — project setup (about 15 minutes)

```
Read CLAUDE.md. Then set up the project skeleton:
- Create the folder structure from CLAUDE.md.
- Create a .venv virtual environment with Python 3.13 and a requirements.txt with pandas, pydantic, duckdb, streamlit, pytest, python-dotenv, anthropic.
- Create .env.example with empty placeholders: ANTHROPIC_API_KEY, LLM_MODEL, SUPABASE_URL, SUPABASE_KEY, SLACK_BOT_TOKEN.
- Check .gitignore excludes .env and .venv.
- Create docs/DECISIONS.md and docs/BUILD_LOG.md with short headings.
- Update the README: one paragraph on what this is, and that it uses fictional data only.
Explain what you did in plain English, then check nothing secret is staged and commit with a clear message. Don't push yet.
```

---

## Prompt 1 — fictional company generator (about 2 hours)

```
Read CLAUDE.md. We're doing Phase 1: the fictional company generator.

First, propose a short plan: the files you'll create, the fields for each CSV, how you'll make realistic working patterns (meetings, focus time, sim runs, leave), how you'll plant each trap with a known count, and how ground truth is calculated. Wait for my OK.

Then build it:
- Deterministic with a fixed seed, so every run produces identical data.
- 25 people, 1 Jul – 31 Dec 2026, Dutch working days and public holidays.
- Write source CSVs to data/raw/ and ground truth to data/truth/.
- Plant every trap type listed in CLAUDE.md at about 5% of person-days in total, and save a traps.csv listing each planted trap (person, date, type).
- Print a summary: people, working days, events per source, traps by type.
- Write pytest tests that check: the data is reproducible, every trap type exists with its expected count, no person-day's true hours exceed contracted hours.

Explain any judgement calls in docs/DECISIONS.md. Run the tests, show me the summary, then commit.
```

**Your checks after Phase 1:**
- [ ] Open 10 random days in the ground truth. Do the R&D / non-R&D calls match the WBSO rules as you understand them?
- [ ] Does every trap type appear in `traps.csv`?
- [ ] Does any of the data look like real people or companies? If so, change it.

---

## Prompt 2 — ledger, rules and dashboard (about 2–3 hours)

```
Read CLAUDE.md and docs/DECISIONS.md. We're doing Phase 2: the ledger, rules and dashboard. No LLM calls yet.

First, propose a short plan: how drafts are built from the signals, the rules.yaml format, which flags each rule raises, and the dashboard pages. Wait for my OK.

Then build it:
- Draft hours per person-day per project from the source data, using simple deterministic logic. Each draft line links to the evidence events behind it.
- Put rules R1–R7 in src/rules/rules.yaml (each with id, wording, type, verified: false, source_section: blank) and a small rule engine that raises flags with the rule ID.
- Score drafts against ground truth: % of person-days within 0.5 hours of the truth, and how many planted traps were flagged (by type). Print this as a scorecard.
- Streamlit dashboard (header says "Fictional company — demo data"): hours vs WBSO allocation by project; flags list filterable by rule; person-day drill-down showing drafted hours, flags and evidence.
- Tests for the rule engine and the scorer.

Record design choices in docs/DECISIONS.md. Run the tests, show me the scorecard, tell me how to open the dashboard, then commit.
```

**Your checks after Phase 2:**
- [ ] Is the scorecard honest? Look at five misses and understand why each one happened.
- [ ] Were all the planted traps caught? If not, which rule should have caught them?
- [ ] Do project totals in the dashboard match the ledger?
- [ ] Write five lines in `docs/BUILD_LOG.md`.

---

## Later phases (Christmas build days)

Prompts for phases 3–7 follow the same pattern: read CLAUDE.md → propose a plan → wait for OK → build → tests → explain → commit. Ask Claude (in chat) to write them when you get there, so they reflect what you learned in phases 1–2.
