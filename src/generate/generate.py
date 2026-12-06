"""Generate the fictional Helio Silicon BV dataset.

How it works, in one paragraph: for every person and every day we first plan
what they *really* did, as a list of time blocks (meeting, focus work, admin,
...). That plan is the ground truth. Each source system (calendar, tickets,
commits, simulation jobs, lab bookings) then gets the trail those blocks would
leave behind, the way real tools would record it. Traps are planted on chosen
person-days by adding misleading evidence while leaving the truth alone.

All randomness comes from one random.Random(seed), and people and days are
always walked in the same order, so the same seed gives identical files.
"""

import random
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pandas as pd

from src.generate import company as C

TS = "%Y-%m-%d %H:%M"
BUCKETS = ["P1", "P2", "P3", "P9", "non_rd"]
ROOT = Path(__file__).resolve().parents[2]
START_TIMES = [time(8, 0), time(8, 30), time(9, 0)]

# Non-R&D activities that the non_rd_tagged_rd trap disguises as project work:
# (title, minutes, attendees, label for the truth reason)
NON_RD_DISGUISES = [
    ("Interview: candidate for {team} team", 60, 3, "hiring interview"),
    ("All-hands: quarterly update", 60, 25, "all-hands"),
    ("Customer demo: evaluation board", 60, 6, "sales demo"),
    ("Training: time management", 90, 12, "generic training"),
]
GENERIC_TRAININGS = ["Training: presentation skills", "Training: first aid", "Training: new expense tool"]


# ---------------------------------------------------------------- calendar helpers

def is_working_day(d: date) -> bool:
    return d.weekday() < 5 and d not in C.PUBLIC_HOLIDAYS


def all_days() -> list[date]:
    n = (C.PERIOD_END - C.PERIOD_START).days + 1
    return [C.PERIOD_START + timedelta(days=i) for i in range(n)]


def working_days() -> list[date]:
    return [d for d in all_days() if is_working_day(d)]


def add_working_days(d: date, n: int) -> date:
    """The date n working days after d (n=0 returns d)."""
    while n > 0:
        d += timedelta(days=1)
        if is_working_day(d):
            n -= 1
    return d


def people_records() -> list[dict]:
    keys = ["person_id", "name", "role", "team", "is_rd", "contracted_hours_week",
            "main_project", "secondary_project", "does_p9"]
    people = [dict(zip(keys, row)) for row in C.PEOPLE]
    for i, p in enumerate(people):
        p["daily_minutes"] = p["contracted_hours_week"] * 60 // 5
        p["start_time"] = START_TIMES[i % len(START_TIMES)]
        p["one_on_one_weekday"] = i % 5
        p["is_lead"] = p["role"].startswith(("Lead", "Senior"))
        p["admin_choices"] = [[15, 30], [30, 45], [15, 30, 45]][i % 3]  # some people do more admin
    return people


# ---------------------------------------------------------------- the builder

class Builder:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)
        self.people = people_records()
        self.rows = defaultdict(list)          # table name -> list of dicts
        self.counters = defaultdict(int)
        self.open_tickets = {}                 # (person, project) -> ticket dict

    def next_id(self, prefix: str, width: int = 5) -> str:
        self.counters[prefix] += 1
        return f"{prefix}-{self.counters[prefix]:0{width}d}"

    # ---- evidence writers (one per source system)

    def calendar(self, pid, start, end, title, attendees, project):
        self.rows["calendar"].append({
            "event_id": self.next_id("EV"), "person_id": pid,
            "start": start.strftime(TS), "end": end.strftime(TS),
            "title": title, "attendees": attendees, "project": project or "",
        })

    def commit(self, pid, team, ts, project, topic):
        verb = self.rng.choice(["fix", "update", "refactor", "add tests for", "clean up"])
        self.rows["commits"].append({
            "commit_id": self.next_id("C", 6), "person_id": pid, "repo": C.TEAMS[team]["repo"],
            "timestamp": ts.strftime(TS), "project": project, "message": f"{verb} {topic}",
        })

    def sim_job(self, pid, project, tool, start, end):
        self.rows["sim_jobs"].append({
            "job_id": self.next_id("JOB"), "person_id": pid, "project": project, "tool": tool,
            "start": start.strftime(TS), "end": end.strftime(TS),
        })

    def lab_booking(self, pid, lab, project, start, end):
        self.rows["lab_bookings"].append({
            "booking_id": self.next_id("LAB", 4), "person_id": pid, "lab": lab, "project": project,
            "start": start.strftime(TS), "end": end.strftime(TS),
        })

    def ticket_move(self, pid, project, topic, ts):
        """Move one of this person's tickets on this project one step forward."""
        flow = ["todo", "in_progress", "in_review", "done"]
        key = (pid, project)
        t = self.open_tickets.get(key)
        if t is None:
            t = {"id": self.next_id("HEL", 4), "title": topic[0].upper() + topic[1:], "status": "todo"}
            self.open_tickets[key] = t
        new = flow[flow.index(t["status"]) + 1]
        self.rows["tickets"].append({
            "ticket_id": t["id"], "person_id": pid, "project": project, "title": t["title"],
            "from_status": t["status"], "to_status": new, "changed_at": ts.strftime(TS),
        })
        t["status"] = new
        if new == "done":
            del self.open_tickets[key]

    def random_time_in(self, start: datetime, end: datetime) -> datetime:
        minutes = int((end - start).total_seconds() // 60)
        return start + timedelta(minutes=self.rng.randint(1, max(1, minutes - 1)))

    # ---- leave

    def make_leave(self) -> dict:
        """Return {(person_id, date): leave type} for working days only."""
        rng, wdays = self.rng, working_days()
        leave = {}
        summer_mondays = [d for d in wdays if d.weekday() == 0 and date(2026, 7, 6) <= d <= date(2026, 8, 17)]
        for p in self.people:
            pid = p["person_id"]
            for d in C.PUBLIC_HOLIDAYS:
                if C.PERIOD_START <= d <= C.PERIOD_END and d.weekday() < 5:
                    leave[(pid, d)] = "public_holiday"
            if rng.random() < 0.85:  # summer holiday of 1-3 weeks
                first = rng.choice(summer_mondays)
                for i in range(7 * rng.choice([1, 2, 2, 3])):
                    d = first + timedelta(days=i)
                    if is_working_day(d):
                        leave[(pid, d)] = "holiday"
            for d in rng.sample(wdays, rng.randint(2, 5)):  # loose days off
                leave.setdefault((pid, d), "holiday")
            if rng.random() < 0.5:  # days off between Christmas and New Year
                for d in wdays:
                    if d >= date(2026, 12, 28):
                        leave.setdefault((pid, d), "holiday")
            i = 0
            while i < len(wdays):  # short sickness spells
                if (pid, wdays[i]) not in leave and rng.random() < 0.012:
                    for d in wdays[i:i + rng.choice([1, 1, 2, 3])]:
                        leave.setdefault((pid, d), "sick")
                    i += 3
                i += 1
        return leave

    # ---- traps

    def choose_traps(self, leave: dict) -> dict:
        """Pick distinct person-days for every trap type. Returns {(pid, date): type}."""
        rng = self.rng
        eng = [p["person_id"] for p in self.people if p["is_rd"]]
        working = [(pid, d) for pid in eng for d in working_days() if (pid, d) not in leave]
        rng.shuffle(working)
        plan, i = {}, 0
        for t in ["non_rd_tagged_rd", "p9_mixed", "missing_confirmation", "duplicate_event", "over_contracted"]:
            for _ in range(C.TRAP_COUNTS[t]):
                plan[working[i]] = t
                i += 1
        on_leave = sorted(k for k, v in leave.items() if k[0] in eng and v in ("holiday", "sick"))
        for k in rng.sample(on_leave, C.TRAP_COUNTS["leave_with_rd"]):
            plan[k] = "leave_with_rd"
        weekends = [(pid, d) for pid in eng for d in all_days() if d.weekday() >= 5]
        for k in rng.sample(weekends, C.TRAP_COUNTS["weekend_no_evidence"]):
            plan[k] = "weekend_no_evidence"
        return plan

    def record_trap(self, pid, d, trap_type, detail):
        self.rows["traps"].append({
            "trap_id": self.next_id("T", 3), "person_id": pid, "date": d.isoformat(),
            "trap_type": trap_type, "detail": detail,
        })

    # ---- planning a day

    def plan_items(self, p, d, trap):
        """The real activities of one working day, as a list of item dicts (no times yet)."""
        rng = self.rng
        main, team = p["main_project"], p["team"]

        def item(minutes, bucket, label, title=None, attendees=0, tag=None, optional=False, kind="meeting"):
            return {"minutes": minutes, "bucket": bucket, "label": label, "title": title,
                    "attendees": attendees, "tag": tag, "optional": optional, "kind": kind}

        first, rest = [], []
        if d.weekday() == 0:
            first.append(item(30, "non_rd", "all-hands", "All-hands", 25, ""))

        if not p["is_rd"]:
            for _ in range(rng.randint(1, 3)):
                title = rng.choice(C.ROLE_MEETINGS[team])
                rest.append(item(rng.choice([30, 60]), "non_rd", "meetings", title, rng.randint(2, 8), ""))
            if p["does_p9"] and rng.random() < 0.12:
                rest.append(item(rng.choice([60, 90, 120]), "P9", "P9 demo prep",
                                 f"Demo prep: {rng.choice(C.TOPICS['P9'])}", 4, "P9"))
            odd = p["daily_minutes"] % 15
            used = sum(x["minutes"] for x in first + rest)
            rest.append(item(p["daily_minutes"] - used - odd, "non_rd", "desk work", kind="admin"))
            rng.shuffle(rest)
            tail = [item(odd, "non_rd", "desk work", kind="admin")] if odd else []
            return first + rest + tail, None

        # --- R&D engineer
        if d.weekday() != 0:
            tag = main if rng.random() < 0.85 else ""
            first.append(item(15, main, "stand-up", f"{main} stand-up", 6, tag))
        if d.weekday() == p["one_on_one_weekday"]:
            rest.append(item(30, "non_rd", "1:1", "1:1 with manager", 2, ""))
        if rng.random() < 0.15:
            proj = main if rng.random() < 0.7 else p["secondary_project"]
            rest.append(item(60, proj, "design review", f"Design review: {rng.choice(C.TOPICS[proj])}",
                             5, proj, optional=True))
        if rng.random() < 0.05:
            rest.append(item(rng.choice([60, 120]), "non_rd", "generic training",
                             rng.choice(GENERIC_TRAININGS), rng.randint(8, 15), "", optional=True))
        if p["is_lead"] and rng.random() < 0.5:
            rest.append(item(60, "non_rd", "team planning", f"{team.capitalize()} team planning",
                             5, "", optional=True))
        if rng.random() < (0.12 if p["is_lead"] else 0.04):
            rest.append(item(60, "non_rd", "hiring interview", f"Interview: candidate for {team} team",
                             3, "", optional=True))
        if p["does_p9"] and rng.random() < 0.06:
            rest.append(item(rng.choice([60, 90, 120]), "P9", "P9 demo prep",
                             f"Demo prep: {rng.choice(C.TOPICS['P9'])}", 4, "P9", optional=True))

        detail = None
        if trap == "non_rd_tagged_rd":
            title, minutes, att, label = rng.choice(NON_RD_DISGUISES)
            rest.append(item(minutes, "non_rd", label, title.format(team=team), att, main))
            detail = f"'{label}' calendar event tagged {main}; it is not R&D"
        elif trap == "p9_mixed":
            tag = rng.choice(["", main])
            rest.append(item(rng.choice([90, 120, 150]), "P9", "P9 demo prep",
                             f"Demo prep: {rng.choice(C.TOPICS['P9'])}", 4, tag))
            detail = f"P9 demo prep {'tagged ' + main if tag else 'with no project tag'}; P9 is not WBSO"

        # Admin also absorbs the odd minutes of 6.4h/7.2h days, so all other blocks
        # are whole quarter-hours, as they would be in a real calendar.
        admin = rng.choice(p["admin_choices"]) + p["daily_minutes"] % 15
        tail = [item(admin, "non_rd", "email/admin", kind="admin")]  # end of the day

        # Keep at least 90 minutes for focus work: drop optional meetings if needed.
        while sum(x["minutes"] for x in first + rest + tail) > p["daily_minutes"] - 90:
            rest.remove(next(x for x in rest if x["optional"]))

        remaining = p["daily_minutes"] - sum(x["minutes"] for x in first + rest + tail)
        while remaining > 0:
            dur = min(remaining, rng.choice([90, 120, 150, 180]))
            if remaining - dur < 45:
                dur = remaining
            proj = main if rng.random() < 0.85 else p["secondary_project"]
            rest.append(item(dur, proj, "focus work", kind="focus"))
            remaining -= dur
        rng.shuffle(rest)
        return first + rest + tail, detail

    def emit_focus(self, p, it, start, end):
        """Write the trail a block of hands-on R&D work leaves behind."""
        rng, pid, team, proj = self.rng, p["person_id"], p["team"], it["bucket"]
        topic = rng.choice(C.TOPICS[proj])
        tools = C.TEAMS[team]["tools"]
        if rng.random() < 0.35:
            self.calendar(pid, start, end, f"Focus: {topic}", 1, proj if rng.random() < 0.85 else "")
        n_commits = 0
        if team in ("design", "verification"):
            if rng.random() < 0.55:
                js = start + timedelta(minutes=rng.randint(5, 20))
                je = start + timedelta(minutes=int(it["minutes"] * rng.uniform(0.5, 0.95)))
                self.sim_job(pid, proj, rng.choice(tools), js, max(je, js + timedelta(minutes=10)))
            n_commits = rng.choice([0, 1, 1, 2])
        elif team == "compiler":
            n_commits = rng.choice([1, 2, 2, 3, 4])
            if rng.random() < 0.25:
                js = start + timedelta(minutes=rng.randint(5, 30))
                self.sim_job(pid, proj, "compiler-regression", js, js + timedelta(minutes=rng.randint(20, 60)))
        elif team == "packaging":
            r = rng.random()
            if r < 0.4:
                self.lab_booking(pid, rng.choice(C.TEAMS[team]["labs"]), proj, start, end)
            elif r < 0.8:
                js = start + timedelta(minutes=rng.randint(5, 20))
                self.sim_job(pid, proj, rng.choice(tools), js,
                             start + timedelta(minutes=int(it["minutes"] * rng.uniform(0.6, 0.95))))
            n_commits = rng.choice([0, 0, 1])
        for _ in range(n_commits):
            self.commit(pid, team, self.random_time_in(start, end), proj, topic)
        if rng.random() < 0.35:
            self.ticket_move(pid, proj, topic, self.random_time_in(start, end))

    def working_day(self, p, d, trap):
        """Plan, lay out and emit one working day. Returns minutes per bucket and labels."""
        rng, pid = self.rng, p["person_id"]
        items, detail = self.plan_items(p, d, trap)
        cursor = datetime.combine(d, p["start_time"]) + timedelta(minutes=rng.choice([0, 0, 15]))
        lunched = False
        minutes, labels = defaultdict(int), defaultdict(list)
        n_cal_before = len(self.rows["calendar"])
        focus_blocks = []
        for it in items:
            # Lunch at noon, or before a long block that would run past 13:00.
            ends = cursor + timedelta(minutes=it["minutes"])
            if not lunched and (cursor.time() >= time(12, 0) or
                                (cursor.time() >= time(11, 30) and ends.time() > time(13, 0))):
                cursor += timedelta(minutes=30)
                lunched = True
            start, end = cursor, cursor + timedelta(minutes=it["minutes"])
            cursor = end
            minutes[it["bucket"]] += it["minutes"]
            if it["label"] not in labels[it["bucket"]]:
                labels[it["bucket"]].append(it["label"])
            if it["kind"] == "meeting":
                self.calendar(pid, start, end, it["title"], it["attendees"], it["tag"])
            elif it["kind"] == "focus":
                self.emit_focus(p, it, start, end)
                focus_blocks.append((start, end, it["bucket"]))

        if trap == "duplicate_event":
            original = rng.choice(self.rows["calendar"][n_cal_before:])
            self.rows["calendar"].append({**original, "event_id": self.next_id("EV")})
            detail = f"calendar event '{original['title']}' appears twice"
        elif trap == "over_contracted":
            s, _, proj = focus_blocks[-1]
            js = s + timedelta(minutes=10)
            self.sim_job(pid, proj, rng.choice(C.TEAMS[p["team"]]["tools"]), js,
                         js + timedelta(hours=rng.randint(9, 13)))
            fs = datetime.combine(d, p["start_time"]) + timedelta(hours=1)
            self.calendar(pid, fs, fs + timedelta(hours=2), f"Focus: {rng.choice(C.TOPICS[proj])}", 1, proj)
            detail = ("unattended overnight sim job plus a double-booked focus block; "
                      "evidence adds up to more than contracted hours")
        return minutes, labels, detail

    # ---- the whole run

    def run(self):
        rng = self.rng
        leave = self.make_leave()
        traps = self.choose_traps(leave)
        for p in self.people:
            pid, daily = p["person_id"], p["daily_minutes"]
            for d in all_days():
                trap = traps.get((pid, d))
                truth = {"person_id": pid, "date": d.isoformat(), "day_type": "working",
                         "contracted_hours": round(daily / 60, 2), "worked_hours": 0.0,
                         **{b: 0.0 for b in BUCKETS}, "reason": ""}
                if d.weekday() >= 5:
                    if trap != "weekend_no_evidence":
                        continue  # no row for ordinary weekends
                    proj = p["main_project"]
                    s = datetime.combine(d, time(rng.choice([9, 10, 13])))
                    self.calendar(pid, s, s + timedelta(hours=rng.choice([3, 4])),
                                  f"Focus: {rng.choice(C.TOPICS[proj])}", 1, proj)
                    detail = f"weekend calendar block tagged {proj}; no commits, jobs or tickets"
                    self.record_trap(pid, d, trap, detail)
                    self.rows["truth"].append({**truth, "day_type": "weekend", "contracted_hours": 0.0,
                                               "reason": f"Weekend, no work done. Note: {detail}"})
                    continue
                if (pid, d) in leave:
                    kind = leave[(pid, d)]
                    self.rows["leave"].append({"person_id": pid, "date": d.isoformat(), "type": kind})
                    reason = {"holiday": "Holiday", "sick": "Sick",
                              "public_holiday": f"Public holiday: {C.PUBLIC_HOLIDAYS.get(d, '')}"}[kind]
                    if trap == "leave_with_rd":
                        proj = p["main_project"]
                        s = datetime.combine(d, time(9, 30))
                        self.calendar(pid, s, s + timedelta(hours=rng.choice([2, 3, 4])),
                                      f"Focus: {rng.choice(C.TOPICS[proj])}", 1, proj)
                        if rng.random() < 0.5:
                            s2 = datetime.combine(d, time(9, 15))
                            self.calendar(pid, s2, s2 + timedelta(minutes=15), f"{proj} stand-up", 6, proj)
                        detail = f"{kind} day, but recurring {proj} calendar blocks were left in place"
                        self.record_trap(pid, d, trap, detail)
                        reason += f", no work done. Note: {detail}"
                    self.rows["truth"].append({**truth, "day_type": kind, "reason": reason})
                    continue

                minutes, labels, detail = self.working_day(p, d, trap)
                if p["is_rd"]:
                    self.confirm(pid, d, trap)
                if trap == "missing_confirmation":
                    detail = "not confirmed within 10 working days"
                if trap:
                    self.record_trap(pid, d, trap, detail)
                parts = []
                for b in BUCKETS:
                    if minutes[b]:
                        name = {"non_rd": "non-R&D", "P9": "P9 (non-WBSO)"}.get(b, b)
                        parts.append(f"{name}: {', '.join(labels[b])} ({minutes[b] / 60:g}h)")
                reason = "; ".join(parts) + (f". Note: {detail}" if detail else "")
                self.rows["truth"].append({
                    **truth, "worked_hours": round(sum(minutes.values()) / 60, 2),
                    **{b: round(minutes[b] / 60, 2) for b in BUCKETS}, "reason": reason,
                })

    def confirm(self, pid, d, trap):
        """Simulated engineer confirmation of a drafted day (needed for the timeliness trap)."""
        rng = self.rng
        if trap == "missing_confirmation":
            if rng.random() < 0.6:
                return  # never confirmed
            delay = rng.randint(C.CONFIRMATION_DEADLINE_WORKING_DAYS + 1, 20)
        else:
            delay = rng.choice([0, 0, 1, 1, 2, 3])
        when = datetime.combine(add_working_days(d, delay), time(16, 0)) + timedelta(minutes=rng.randint(0, 150))
        self.rows["confirmations"].append({"person_id": pid, "date": d.isoformat(), "confirmed_at": when.strftime(TS)})


# ---------------------------------------------------------------- public API

RAW_TABLES = ["people", "projects", "calendar", "tickets", "commits", "sim_jobs",
              "lab_bookings", "leave", "confirmations"]
TRUTH_TABLES = ["truth_daily", "traps"]

COLUMNS = {
    "calendar": ["event_id", "person_id", "start", "end", "title", "attendees", "project"],
    "tickets": ["ticket_id", "person_id", "project", "title", "from_status", "to_status", "changed_at"],
    "commits": ["commit_id", "person_id", "repo", "timestamp", "project", "message"],
    "sim_jobs": ["job_id", "person_id", "project", "tool", "start", "end"],
    "lab_bookings": ["booking_id", "person_id", "lab", "project", "start", "end"],
    "leave": ["person_id", "date", "type"],
    "confirmations": ["person_id", "date", "confirmed_at"],
    "traps": ["trap_id", "person_id", "date", "trap_type", "detail"],
}


def generate(seed: int = C.SEED) -> dict[str, pd.DataFrame]:
    """Build every table in memory. Same seed -> identical tables."""
    b = Builder(seed)
    b.run()
    people = pd.DataFrame(b.people)[["person_id", "name", "role", "team", "is_rd",
                                     "contracted_hours_week", "main_project"]]
    projects = pd.DataFrame(C.PROJECTS, columns=["project_id", "name", "is_wbso", "allocated_hours"])
    tables = {"people": people, "projects": projects,
              "truth_daily": pd.DataFrame(b.rows["truth"])}
    for name, cols in COLUMNS.items():
        tables[name] = pd.DataFrame(b.rows[name], columns=cols)
    return tables


def write(tables: dict[str, pd.DataFrame], root: Path = ROOT) -> None:
    for folder, names in (("raw", RAW_TABLES), ("truth", TRUTH_TABLES)):
        out = Path(root) / "data" / folder
        out.mkdir(parents=True, exist_ok=True)
        for name in names:
            tables[name].to_csv(out / f"{name}.csv", index=False, lineterminator="\n")


def summary(tables: dict[str, pd.DataFrame]) -> str:
    people, truth, traps = tables["people"], tables["truth_daily"], tables["traps"]
    wd = working_days()
    n_pd = len(people) * len(wd)
    lines = [
        "Helio Silicon BV (FICTIONAL) - generated dataset",
        f"Period:        {C.PERIOD_START} to {C.PERIOD_END}",
        f"People:        {len(people)} ({int(people.is_rd.sum())} R&D, {int((~people.is_rd).sum())} non-R&D)",
        f"Working days:  {len(wd)} (public holidays on weekdays: "
        f"{', '.join(v for k, v in C.PUBLIC_HOLIDAYS.items() if k in set(all_days()) and k.weekday() < 5)})",
        f"Person-days:   {n_pd} working",
        "",
        "Source rows:",
    ]
    for name in RAW_TABLES[2:]:
        lines.append(f"  {name:<14}{len(tables[name]):>7,}")
    lines += ["", "Traps planted:"]
    counts = traps.trap_type.value_counts()
    for t in C.TRAP_COUNTS:
        lines.append(f"  {t:<22}{counts.get(t, 0):>4}")
    lines.append(f"  {'total':<22}{len(traps):>4}  ({len(traps) / n_pd:.1%} of working person-days)")
    lines += ["", "True hours vs allocation:"]
    for pid, name, wbso, alloc in C.PROJECTS:
        h = truth[pid].sum()
        extra = f" of {alloc:,} allocated ({h / alloc:.0%})" if wbso else " (non-WBSO)"
        lines.append(f"  {pid}  {h:>8,.1f}h{extra}")
    lines.append(f"  non-R&D {truth.non_rd.sum():>6,.1f}h")
    return "\n".join(lines)


def main():
    tables = generate()
    write(tables)
    print(summary(tables))


if __name__ == "__main__":
    main()
