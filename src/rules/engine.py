"""A small rule engine: rules.yaml says WHICH flags exist; this file says HOW each is checked.

Every check is a plain function that looks at one drafted Day and returns a
list of details (empty list = nothing wrong). Every flag raised carries the
rule ID it belongs to, so each decision can be traced back to a rule.
"""

from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yaml

from src.generate.company import CONFIRMATION_DEADLINE_WORKING_DAYS, PUBLIC_HOLIDAYS
from src.ledger.draft import Day, event_key, is_non_rd_title, is_p9_title

RULES_FILE = Path(__file__).with_name("rules.yaml")
# The ledger is judged as if the period has closed: 31 Jan 2027 is after every
# confirmation deadline for July-December 2026.
AS_OF = date(2027, 1, 31)
EVIDENCE_TOLERANCE_MINUTES = 15
FLAG_COLUMNS = ["flag_id", "person_id", "date", "rule_id", "flag", "severity", "detail"]

CHECKS = {}


def check(fn):
    """Register a check function under its own name (which is the flag name)."""
    CHECKS[fn.__name__] = fn
    return fn


def load_rules(path: Path = RULES_FILE) -> list[dict]:
    return yaml.safe_load(Path(path).read_text())["rules"]


def add_working_days(d: date, n: int) -> date:
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5 and d not in PUBLIC_HOLIDAYS:
            n -= 1
    return d


def _wbso_items(day: Day, wbso: set) -> list[dict]:
    rows = day.calendar + day.commits + day.tickets + day.sim_jobs + day.lab_bookings
    return [r for r in rows if r["project"] in wbso]


# ---------------------------------------------------------------- R1

@check
def duplicate_event(day: Day, wbso: set) -> list[str]:
    counts = Counter(event_key(ev) for ev in day.calendar)
    return [f"'{k[2]}' at {k[0][11:]} appears {n} times" for k, n in counts.items() if n > 1]


@check
def no_supporting_evidence(day: Day, wbso: set) -> list[str]:
    if day.day_type != "weekend":
        return []
    rd = [ev for ev in day.calendar if ev["project"] in wbso]
    if rd and not (day.commits or day.tickets or day.sim_jobs or day.lab_bookings):
        return [f"{len(rd)} weekend calendar block(s) tagged {rd[0]['project']}; "
                "no commits, jobs, lab bookings or tickets"]
    return []


@check
def unassigned_time(day: Day, wbso: set) -> list[str]:
    h = day.hours("unassigned")
    return [f"{h:g}h could not be tied to a project"] if h > 0 else []


# ---------------------------------------------------------------- R2

@check
def late_confirmation(day: Day, wbso: set) -> list[str]:
    if not day.is_rd or day.day_type != "working":
        return []
    deadline = add_working_days(date.fromisoformat(day.date), CONFIRMATION_DEADLINE_WORKING_DAYS)
    if deadline >= AS_OF:
        return []  # still within time
    if not day.confirmed_at:
        return [f"not confirmed; deadline was {deadline}"]
    if date.fromisoformat(day.confirmed_at[:10]) > deadline:
        return [f"confirmed {day.confirmed_at[:10]}; deadline was {deadline}"]
    return []


# ---------------------------------------------------------------- R3

@check
def rd_on_leave(day: Day, wbso: set) -> list[str]:
    if day.day_type not in ("holiday", "sick", "public_holiday"):
        return []
    items = _wbso_items(day, wbso)
    return [f"{day.day_type} day with {len(items)} R&D evidence item(s)"] if items else []


# ---------------------------------------------------------------- R4

@check
def non_wbso_work(day: Day, wbso: set) -> list[str]:
    return [f"'{ev['title']}' is P9 work but tagged '{ev['project'] or 'none'}'"
            for ev in day.calendar if is_p9_title(ev["title"]) and ev["project"] != "P9"]


# ---------------------------------------------------------------- R5

@check
def calendar_only_rd(day: Day, wbso: set) -> list[str]:
    if day.day_type != "working":
        return []
    technical = {r["project"] for r in day.commits + day.tickets + day.sim_jobs + day.lab_bookings}
    return [f"{day.hours(p):g}h on {p} backed only by calendar entries"
            for p in sorted(wbso) if day.minutes[p] >= 60 and p not in technical]


# ---------------------------------------------------------------- R6

@check
def non_rd_tagged_rd(day: Day, wbso: set) -> list[str]:
    return [f"'{ev['title']}' tagged {ev['project']}"
            for ev in day.calendar if is_non_rd_title(ev["title"]) and ev["project"] in wbso]


# ---------------------------------------------------------------- R7

@check
def evidence_exceeds_contract(day: Day, wbso: set) -> list[str]:
    if day.day_type != "working":
        return []
    if day.evidence_minutes > day.contracted_minutes + EVIDENCE_TOLERANCE_MINUTES:
        return [f"evidence covers {day.evidence_minutes / 60:.1f}h; contract is {day.contracted_hours:g}h"]
    return []


# ---------------------------------------------------------------- running the rules

def run_rules(days: list[Day], wbso: set, rules: list[dict] | None = None) -> pd.DataFrame:
    rules = rules if rules is not None else load_rules()
    rows = []
    for day in days:
        for rule in rules:
            for flag in rule["flags"]:
                for detail in CHECKS[flag["name"]](day, wbso):
                    rows.append({"person_id": day.person_id, "date": day.date, "rule_id": rule["id"],
                                 "flag": flag["name"], "severity": flag["severity"], "detail": detail})
    flags = pd.DataFrame(rows, columns=FLAG_COLUMNS[1:])
    flags.insert(0, "flag_id", [f"F-{i + 1:05d}" for i in range(len(flags))])
    return flags
