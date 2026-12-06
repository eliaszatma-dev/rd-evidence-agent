"""Draft each person-day's hours from the source data in data/raw.

This module must never read the answer key (the truth folder). At a real
company there is no answer key, so the ledger must work without one.

How one working day is drafted:
  1. Calendar events are sorted into buckets by their TITLE first, then their
     project tag. Titles starting "Interview", "All-hands", "Training:",
     "Customer demo", "1:1" or "<team> team planning" are non-R&D; "Demo
     prep" is P9. A wrong tag
     can never turn a meeting into R&D. Duplicate events count once, and
     overlapping events never count the same minute twice.
  2. Lab bookings count as blocks of their project.
  3. A standard 30-minute admin allowance is non-R&D (admin leaves no trail).
  4. The rest of the contracted day is split across projects in proportion to
     how much free time sits nearest to each project's commits, ticket moves
     and sim jobs (see time_votes).
  5. If there is no such evidence at all, the rest stays `unassigned`, which
     is NOT R&D.
Days off (leave, sickness, public holiday, weekend) are drafted at zero; any
evidence on them is kept and shown, and the rules flag it.
"""

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from src.generate.company import PERIOD_END, PERIOD_START, PUBLIC_HOLIDAYS

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"

BUCKETS = ["P1", "P2", "P3", "P9", "non_rd", "unassigned"]
ADMIN_MINUTES = 30
# Meeting types are matched on how the title STARTS ("Training: ..."), not on a
# word anywhere: "DDR PHY training sequence" is R&D, "Training: first aid" is not.
NON_RD_PATTERN = re.compile(r"^(all-hands|1:1|interview|training:|customer demo|\w+ team planning)", re.I)
P9_PATTERN = re.compile(r"^demo prep", re.I)
POINT_SOURCES = ("commits", "tickets", "sim_jobs")
SOURCES = {  # source -> (id column, time column)
    "calendar": ("event_id", "start"),
    "commits": ("commit_id", "timestamp"),
    "tickets": ("ticket_id", "changed_at"),
    "sim_jobs": ("job_id", "start"),
    "lab_bookings": ("booking_id", "start"),
}


@dataclass
class Day:
    """Everything known about one person-day, plus the draft built from it."""
    person_id: str
    date: str
    day_type: str                   # working, holiday, sick, public_holiday, weekend
    is_rd: bool
    contracted_hours: float         # 0 on days off
    calendar: list = field(default_factory=list)      # raw rows, duplicates included
    commits: list = field(default_factory=list)
    tickets: list = field(default_factory=list)
    sim_jobs: list = field(default_factory=list)
    lab_bookings: list = field(default_factory=list)
    confirmed_at: str = ""          # "" = never confirmed
    minutes: dict = field(default_factory=lambda: defaultdict(int))       # bucket -> drafted minutes
    basis: dict = field(default_factory=lambda: defaultdict(Counter))     # bucket -> {how: minutes}
    evidence: list = field(default_factory=list)      # (source, row, counted_as)
    evidence_minutes: int = 0       # all evidence time put together, overlaps once (for R7)

    @property
    def contracted_minutes(self) -> int:
        return round(self.contracted_hours * 60)

    def hours(self, bucket: str) -> float:
        return round(self.minutes[bucket] / 60, 2)


# ---------------------------------------------------------------- helpers

def minute_of(ts: str, day: str) -> int:
    """Minutes since midnight of `day` (can be more than 1440 for overnight jobs)."""
    t = pd.Timestamp(ts)
    return int((t - pd.Timestamp(day)).total_seconds() // 60)


def event_key(ev: dict) -> tuple:
    return (ev["start"], ev["end"], ev["title"], ev["project"])


def is_non_rd_title(title: str) -> bool:
    return bool(NON_RD_PATTERN.match(title))


def is_p9_title(title: str) -> bool:
    return bool(P9_PATTERN.match(title))


def classify_event(ev: dict, is_rd: bool, wbso: set) -> str | None:
    """Bucket for a calendar event, or None if its project must be inferred."""
    if is_p9_title(ev["title"]):
        return "P9"
    if not is_rd or is_non_rd_title(ev["title"]):
        return "non_rd"
    if ev["project"] in wbso:
        return ev["project"]
    m = re.search(r"\bP\d\b", ev["title"])  # e.g. "P2 stand-up" with no tag
    if m and m.group() in wbso:
        return m.group()
    return None


def point_rows(day: Day):
    """(source, row, time) for every point-in-time piece of evidence."""
    for src in POINT_SOURCES:
        time_col = SOURCES[src][1]
        for row in getattr(day, src):
            yield src, row, row[time_col]


# ---------------------------------------------------------------- drafting one day

def draft_day(day: Day, wbso: set) -> None:
    """Fill day.minutes, day.basis, day.evidence and day.evidence_minutes."""
    # Time covered by any evidence, overlaps counted once (used by rule R7).
    covered = set()
    seen = set()
    for ev in day.calendar:
        if event_key(ev) not in seen:
            seen.add(event_key(ev))
            covered.update(range(minute_of(ev["start"], day.date), minute_of(ev["end"], day.date)))
    for row in day.sim_jobs + day.lab_bookings:
        covered.update(range(minute_of(row["start"], day.date), minute_of(row["end"], day.date)))
    day.evidence_minutes = len(covered)

    if day.day_type != "working":
        for src in SOURCES:
            for row in getattr(day, src):
                day.evidence.append((src, row, f"not counted ({day.day_type})"))
        return

    # Point evidence (commits, tickets, sim jobs) by project, for inference and splitting.
    points = [(src, row, minute_of(t, day.date)) for src, row, t in point_rows(day)]
    day_projects = Counter(row["project"] for _, row, _ in points if row["project"] in wbso)

    def infer(start: int, end: int) -> str:
        inside = Counter(r["project"] for _, r, m in points if start <= m < end and r["project"] in wbso)
        best = inside or day_projects
        return best.most_common(1)[0][0] if best else "unassigned"

    # 1-2. Blocks: calendar events (duplicates once) and lab bookings.
    blocks, seen = [], set()
    for ev in day.calendar:
        if event_key(ev) in seen:
            day.evidence.append(("calendar", ev, "not counted (duplicate)"))
            continue
        seen.add(event_key(ev))
        s, e = minute_of(ev["start"], day.date), minute_of(ev["end"], day.date)
        bucket = classify_event(ev, day.is_rd, wbso) or infer(s, e)
        # Meetings first, so a double-booked focus block can't take their minutes.
        priority = 0 if bucket in ("non_rd", "P9") else (1 if int(ev["attendees"]) > 1 else 3)
        blocks.append((priority, s, e, bucket, "calendar", ev))
    for row in day.lab_bookings:
        s, e = minute_of(row["start"], day.date), minute_of(row["end"], day.date)
        bucket = row["project"] if row["project"] in wbso else infer(s, e)
        blocks.append((2, s, e, bucket, "lab_bookings", row))

    taken = {}
    for _, s, e, bucket, src, row in sorted(blocks, key=lambda b: (b[0], b[1])):
        got = 0
        for m in range(s, e):
            if m not in taken:
                taken[m] = bucket
                got += 1
        day.minutes[bucket] += got
        day.basis[bucket][src] += got
        day.evidence.append((src, row, bucket if got else "not counted (overlaps another event)"))

    # Point evidence marks the moments someone was working on a project.
    marks = []
    for src, row, m in points:
        project = row["project"] if row["project"] in wbso else None
        day.evidence.append((src, row, project or "not counted (no WBSO project)"))
        if project:
            marks.append((m, project))
            if src == "sim_jobs":  # a job's end is a second mark (unattended overnight runs cut at 4h)
                marks.append((min(minute_of(row["end"], day.date), m + 240), project))
    votes = time_votes(taken, marks, blocks, day.contracted_minutes)

    # 3-5. Fill the rest of the contracted day.
    booked = len(taken)
    contract = day.contracted_minutes
    if booked > contract:
        trim_to_contract(day, booked - contract, wbso)
        return
    admin = min(ADMIN_MINUTES, contract - booked)
    day.minutes["non_rd"] += admin
    day.basis["non_rd"]["admin allowance"] += admin
    rest = contract - booked - admin
    if rest <= 0:
        return
    if not day.is_rd:
        day.minutes["non_rd"] += rest
        day.basis["non_rd"]["desk work"] += rest
    elif not votes:
        day.minutes["unassigned"] += rest
        day.basis["unassigned"]["no evidence"] += rest
    else:
        for project, share in split(rest, votes).items():
            day.minutes[project] += share
            day.basis[project]["split by timing of commits/jobs/tickets"] += share


def time_votes(taken: dict, marks: list, blocks: list, contract: int) -> Counter:
    """Minutes of free time per project: each free minute goes to the nearest mark.

    Free time is the part of the working day not covered by calendar events or
    lab bookings. Each stretch of free time is shared out among the marks
    (commits, ticket moves, job starts/ends) that fall inside it, minute by
    minute, to whichever mark is closest. A stretch with no marks gets nothing.
    The result is used as proportions, not as exact minutes.

    The working day runs from the first piece of evidence until at least the
    contracted hours plus a 30-minute lunch later, so work after the last
    commit of the day still counts.
    """
    if not marks:
        return Counter()
    edges = [m for m, _ in marks] + [b[1] for b in blocks] + [b[2] for b in blocks]
    start = min(edges)
    end = max(max(edges) + 1, start + contract + 30)
    free = [m for m in range(start, end) if m not in taken]
    runs, run = [], []
    for m in free:
        if run and m != run[-1] + 1:
            runs.append(run)
            run = []
        run.append(m)
    if run:
        runs.append(run)
    votes = Counter()
    for run in runs:
        inside = [(m, p) for m, p in marks if run[0] <= m <= run[-1]]
        for minute in run if inside else []:
            votes[min(inside, key=lambda mp: abs(mp[0] - minute))[1]] += 1
    if not votes:  # e.g. a single commit: no stretch to measure, so count marks in free time
        votes = Counter(p for m, p in marks if m not in taken)
    return votes


def split(total: int, votes: Counter) -> dict:
    """Split `total` minutes in proportion to votes; leftovers go to the biggest."""
    weight = sum(votes.values())
    shares = {p: total * v // weight for p, v in votes.items()}
    shares[votes.most_common(1)[0][0]] += total - sum(shares.values())
    return shares


def trim_to_contract(day: Day, excess: int, wbso: set) -> None:
    """Evidence fills more than the contracted day: cut R&D first (never inflate)."""
    order = sorted(wbso, key=lambda p: -day.minutes[p]) + ["P9", "unassigned", "non_rd"]
    for bucket in order:
        cut = min(excess, day.minutes[bucket])
        day.minutes[bucket] -= cut
        day.basis[bucket]["capped at contract"] -= cut
        excess -= cut
        if not excess:
            break


# ---------------------------------------------------------------- all days

def load_raw(raw_dir: Path = RAW) -> dict[str, pd.DataFrame]:
    names = ["people", "projects", "leave", "confirmations", *SOURCES]
    return {n: pd.read_csv(Path(raw_dir) / f"{n}.csv", dtype=str, keep_default_na=False) for n in names}


def period_days() -> list[date]:
    return [PERIOD_START + timedelta(days=i) for i in range((PERIOD_END - PERIOD_START).days + 1)]


def build_days(raw: dict[str, pd.DataFrame]) -> tuple[list[Day], set]:
    """One drafted Day for every working day, every day off, and any weekend with evidence."""
    projects = raw["projects"]
    wbso = set(projects.loc[projects.is_wbso == "True", "project_id"])
    leave = {(r.person_id, r.date): r.type for r in raw["leave"].itertuples()}
    confirmed = {(r.person_id, r.date): r.confirmed_at for r in raw["confirmations"].itertuples()}
    found = defaultdict(lambda: defaultdict(list))
    for src, (_, time_col) in SOURCES.items():
        for row in raw[src].to_dict("records"):
            found[(row["person_id"], row[time_col][:10])][src].append(row)

    days = []
    for p in raw["people"].to_dict("records"):
        for d in period_days():
            key = (p["person_id"], d.isoformat())
            if key in leave:
                day_type = leave[key]
            elif d.weekday() >= 5:
                day_type = "weekend"
            elif d in PUBLIC_HOLIDAYS:
                day_type = "public_holiday"
            else:
                day_type = "working"
            if day_type == "weekend" and key not in found:
                continue
            day = Day(
                person_id=p["person_id"], date=key[1], day_type=day_type, is_rd=p["is_rd"] == "True",
                contracted_hours=int(p["contracted_hours_week"]) / 5 if day_type == "working" else 0.0,
                confirmed_at=confirmed.get(key, ""), **found.get(key, {}),
            )
            draft_day(day, wbso)
            days.append(day)
    return days, wbso
