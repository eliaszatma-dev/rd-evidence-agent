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
