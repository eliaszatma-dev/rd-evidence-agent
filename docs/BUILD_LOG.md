# Build log

One entry per working session: what was built, what broke, what's next.

## 2026-12-06 — Project skeleton
- **Built:** folder structure, requirements.txt, .env.example, docs stubs, README.
- **Broke:** nothing yet.
- **Next:** Phase 1 — fictional company generator.
- **Python:** 3.13 was not installed; installed it with Homebrew (`python@3.13`) and built `.venv` on it. Top-level packages pinned in requirements.txt.

## 2026-12-06 — Phase 1: fictional company generator
- **Built:** `src/generate/` (company facts in `company.py`, generator in `generate.py`, run with `python -m src.generate`). It writes 9 source CSVs to `data/raw/`, plus `truth_daily.csv` and `traps.csv` to `data/truth/`. The output is deterministic (seed 20260701) and takes under a second to generate. There are 11 tests in `tests/test_generate.py`.
- **Numbers:** 25 people (20 R&D), 131 working days, 3,275 working person-days, 165 traps (5.0%) across 7 types.
- **Broke:** one test counted Christmas Day as part of the 131 working days. The test was wrong, not the data, and it's fixed.
- **Next:** Phase 2: draft hours from `data/raw/` only, apply rules R1–R7, score against the truth, Streamlit dashboard.
- **Sense check (same day):** I looked at 10 random days next to their evidence, and the R&D / non-R&D calls match rules R4–R6. Across the whole dataset there is no evidence on leave or weekend days except planted traps, no overlapping calendar events except planted ones, and all-hands only falls on Mondays. Fixed: R&D share too uniform, odd calendar times, ticket titles losing capitals ("Ecc" → "ECC"), late lunches.

## 2026-12-06 — Phase 2: ledger, rules and dashboard
- **Built:** drafting from `data/raw` only (`src/ledger/draft.py`), rules R1–R8 in `src/rules/rules.yaml` with a rule engine raising 9 kinds of flag (`src/rules/engine.py`), the scorer (`src/ledger/score.py`) and a Streamlit dashboard (`app/dashboard.py`). `python -m src.ledger` builds everything and prints the scorecard. There are 35 new tests, 46 in total.
- **Scorecard:** 93.1% of person-days have every bucket within 0.5h, and 98.5% have the WBSO total within 0.5h. All 165 planted traps are caught by the expected rule. No day is over-claimed.
- **Broke:** (1) The keyword "training" turned "DDR PHY training sequence" into non-R&D, so keywords now match at the start of the title only. (2) Dec 26 (a Saturday and a public holiday) was treated as a day off for everyone. (3) The first attempt at timing-based splitting left too much real work unassigned. (4) The scorer crashed on an empty flag list.
- **Known limit:** hours sometimes land on the wrong WBSO project (P1 +48h, P3 −74h over the half-year). The total is right.
- **Next:** your Phase 2 checks (look at five misses, check the dashboard totals), then Phase 3: Supabase and the Slack confirmation loop.

### Phase 2 checks (same day)
- **Misses:** 215 of 3,315 person-days (6.5%) miss by more than 0.5h. About three quarters have the right WBSO total but the wrong project mix. The rest are time with no evidence, which is left as `unassigned` on purpose. In 27 of the wrong-mix days, a project the engineer really worked on left no trace at all that day, so no rule could have found it.
- **Bug found while checking:** the last commit of the day fell one minute outside the time window, and work after the last piece of evidence was ignored. Fixed: accuracy went from 93.1% to 93.5%, and wrong-project days from 168 to 157.
- **Traps:** all 165 caught by the expected rule. The seven trap-specific flags fire *only* on planted trap days. Every flag on other days is `unassigned_time` or `calendar_only_rd`: thin evidence that needs a human.
- **Dashboard vs ledger:** they match exactly. 14,901 WBSO hours, project totals 6,182.3 / 4,566.3 / 4,152.4, 406 days needing review, 434 flags.
- **Lesson:** the scorecard is only honest because we looked at individual misses. Two of this phase's three real bugs (the "training" keyword and the window edge) were found by reading examples, not from the headline number.
