# Decisions

Design choices for the R&D Evidence Agent. Each entry: the decision, the options considered, and why.

## Template

### YYYY-MM-DD — Decision title
- **Decision:**
- **Options considered:**
- **Why:**

### 2026-12-06 — Pin top-level package versions
- **Decision:** requirements.txt pins exact versions (`==`) of the seven packages we use directly.
- **Options considered:** unpinned names; pin everything via `pip freeze`; pin only top-level packages.
- **Why:** pinning means the project installs the same way next month; pinning only top-level keeps the file short and readable.

### 2026-12-06 — Generate the truth first, then derive the evidence from it
- **Decision:** For each person-day the generator first plans what really happened (time blocks with a project and an R&D yes/no). That plan is the ground truth. Calendar events, commits, tickets, sim jobs and lab bookings are then written as the trail those blocks would leave.
- **Options considered:** generate the evidence first and work out the truth afterwards; generate both independently.
- **Why:** the answer key is then correct by construction, and the evidence is realistic in being incomplete. Not every focus block has a calendar event, and admin time leaves no trail at all. That's what the Phase 2 drafting will face in real life.

### 2026-12-06 — Daily contracted hours = weekly hours ÷ 5
- **Decision:** Everyone works five days. A 32-hour contract means 6.4 hours a day, not four 8-hour days. Weekly contracts are 32, 36 or 40 hours. On a normal working day, true worked hours equal contracted daily hours.
- **Options considered:** model 4-day weeks for part-timers (common in the Netherlands); let true hours vary below the contract.
- **Why:** it keeps every later phase simpler, since "a working day" means the same thing for everyone. The over-hours trap still works because it's about evidence exceeding the contract. A 4-day week can be added later if needed.

### 2026-12-06 — Hard-code the Dutch public holidays
- **Decision:** The holidays are a small dict in `company.py` instead of the `holidays` package.
- **Why:** only one public holiday falls on a weekday in the period: Christmas Day, Friday 25 Dec 2026. Boxing Day is a Saturday. A new dependency isn't worth it for one date. New Year's Day 2027 is included because confirmation deadlines can run into January.

### 2026-12-06 — Simulated confirmations so the "missing days" trap has something to be missing from
- **Decision:** The generator writes `confirmations.csv` (person, date, confirmed_at) for every worked day of an R&D engineer. Normal days are confirmed within 0–3 working days. Trap days are either never confirmed (about 60%) or confirmed after 11–20 working days.
- **Options considered:** skip this trap until Phase 3, when real confirmations exist.
- **Why:** you asked for every trap type in Phase 1, and the timeliness rule (R2) needs test data. In Phase 3, real Slack confirmations replace this file.

### 2026-12-06 — How each trap is planted, and what the truth says
- **Decision:** There is exactly one trap per person-day, with fixed counts in `company.py` (165 in total, 5.0% of the 3,275 working person-days). Traps only add misleading evidence. They never change what really happened:
  - `leave_with_rd` (25): a holiday or sick day where recurring project calendar blocks were left in place. Truth: 0 hours.
  - `non_rd_tagged_rd` (30): a hiring interview, all-hands, sales demo or generic training tagged with a WBSO project. Truth: non-R&D.
  - `p9_mixed` (25): P9 demo prep that is untagged or tagged with a WBSO project. Truth: P9 hours, which are not WBSO.
  - `missing_confirmation` (25): see above. Truth: hours unchanged.
  - `duplicate_event` (25): a calendar event copied under a new ID. Truth: counted once.
  - `over_contracted` (20): an unattended overnight sim job plus a double-booked focus block, so the evidence adds up to more than the contract. Truth: stays at contracted hours.
  - `weekend_no_evidence` (15): a Saturday or Sunday project calendar block with no commits, jobs or tickets. Truth: 0 hours (these days get a truth row with day_type `weekend`).
- **Options considered:** let traps stack on the same day; plant traps on non-R&D staff too.
- **Why:** one trap per day makes scoring clean, because a missed trap can be pinned to one cause. Traps are planted only on R&D engineers, because that's where an inflated claim would come from.

### 2026-12-06 — What counts as R&D in the ground truth
- **Decision:** R&D means hands-on technical work (focus work, sim runs, lab time), project stand-ups and design reviews on P1–P3. Non-R&D means all-hands, 1:1s, hiring, generic training, sales demos, email/admin and all work by the five non-R&D staff. P9 gets its own column and never counts as WBSO.
- **Why:** this follows the starter rules R4–R6 in CLAUDE.md. Whether stand-ups and design reviews count is a judgement call that needs checking against the RVO manual in Phase 5.

### 2026-12-06 — Allocations set so the projects tell different stories
- **Decision:** Applied-for hours are P1 7,000, P2 4,300 and P3 4,500. Against the generated truth that makes P1 under-runs (88%), P2 over-runs (106%) and P3 lands just under (94%).
- **Why:** a dashboard where every project is exactly on budget shows nothing. Over-running P2 also tests "never inflate": hours beyond the allocation must still be reported honestly and not moved to another project.

### 2026-12-06 — Commit the generated CSVs
- **Decision:** The generated data in `data/raw/` and `data/truth/` (about 2 MB) is committed. A test fails if the committed files are stale.
- **Why:** reviewers can browse the data on GitHub without running anything. Because the generator is deterministic, committing the output loses nothing.

### 2026-12-06 — The ledger must never read the ground truth
- **Decision:** From Phase 2 on, drafting and rules may only read `data/raw/`. `data/truth/` is used only by scoring.
- **Why:** at a real company there's no answer key. If the ledger peeked at the truth, the scorecard would be meaningless. Phase 2 will add a test to enforce this.

### 2026-12-06 — Realism tweaks after a sense check
- **Decision:** Leads and seniors get extra non-R&D time (team planning and more hiring interviews). People differ in how much admin they do. Odd minutes from 6.4h and 7.2h days go into an end-of-day admin slot, so every calendar time is a whole quarter-hour. Lunch moves earlier instead of falling after a long block.
- **Why:** the first run gave every engineer almost the same R&D share (89–92%), which doesn't look like a real team. It also had calendar times like 15:54. The R&D share now ranges from 79% (senior design engineer) to 92%.

### 2026-12-06 — Phase 2: CSV files, not DuckDB
- **Decision:** The ledger is four CSVs in `data/ledger/`: days, lines, evidence and flags. DuckDB is skipped, and Phase 3 moves straight to Supabase.
- **Options considered:** a DuckDB file, as CLAUDE.md originally said.
- **Why:** at about 35,000 rows, pandas reads everything in under a second, and CSVs open in Excel and on GitHub. DuckDB would add a step without changing any result.

### 2026-12-06 — How a day is drafted (rules only, no AI)
- **Decision:** Calendar events are bucketed by title first, then by tag. Lab bookings count as project blocks. 30 minutes a day is assumed admin (non-R&D). The rest of the contracted day is split across projects in proportion to how much free time sits nearest to each project's commits, ticket moves and sim jobs. With no such evidence, the rest stays `unassigned`, which is not R&D.
- **Options considered:**
  - (a) Split by the *number* of commits, jobs and tickets per project. This got 89.6% of days right, but two P2 commits counted the same as two P1 commits regardless of time.
  - (b) Give each project only the minutes nearest its evidence and leave everything else unassigned. This got 85.3%, because real work at the start and end of the day fell outside the evidence window.
  - (c) Use (b)'s timing only to set the proportions. **Chosen: 93.1%, later 93.5%.**
- **Why:** (c) is the most accurate of the three and still deterministic and explainable. Every line's `basis` column says where its hours came from.

### 2026-12-06 — Match meeting types on how the title starts, not on any word
- **Decision:** A title is non-R&D only if it *starts* with a meeting type ("Training:", "Interview", "All-hands", "1:1", "Customer demo", "… team planning").
- **Why:** the first version matched "training" anywhere, so "Focus: DDR PHY training sequence", which is real R&D, became non-R&D, and 176 false flags appeared. Keyword rules are brittle. Phase 5 (rules lookup) is where an AI model can judge free-text titles. A test now guards against this case.

### 2026-12-06 — Which flag catches which trap, and the as-of date
- **Decision:** Each trap type has one expected flag (see `TRAP_FLAG` in `src/ledger/score.py`). A trap counts as caught only if that flag is raised on that exact person-day. Lateness (R2) is judged as of 31 Jan 2027, after every deadline in the period.
- **Why:** catching a trap by accident with an unrelated flag shouldn't count. The as-of date treats the half-year as closed, which is how finance would review it.

### 2026-12-06 — What "never inflate" means in the tests
- **Decision:** Three guards are tested. No person-day's WBSO total may be drafted more than 0.5h above the truth. The period's WBSO total may never exceed the truth. No single project may be more than 2% above its true total.
- **Options considered:** require every project to be at or below the truth.
- **Why:** rules-only drafting sometimes puts hours on the wrong WBSO project when an engineer works on two in one day. The total stays right (14,901h drafted vs 14,903h true), but P1 ends up +48h and P3 −74h. The scorecard reports this openly as "project-days drafted more than 0.5h above the truth". Requiring every project to be at or below the truth would just make the test flaky. The real fix is better attribution in a later phase.

### 2026-12-06 — Flags that fire on days without a planted trap
- **Decision:** `unassigned_time` (R1) and `calendar_only_rd` (R5) are kept even though they fire on ordinary days (156 and 97 days).
- **Why:** they're not false alarms. They mark days where the evidence really is thin. A human should look, and the draft deliberately doesn't guess.
