"""Small builders for hand-made test days (fictional data only)."""

from src.ledger.draft import Day

WBSO = {"P1", "P2", "P3"}
DATE = "2026-07-01"  # a Wednesday


def ev(start, end, title, project="", attendees=1, eid="EV-1", date=DATE):
    return {"event_id": eid, "person_id": "E99", "start": f"{date} {start}", "end": f"{date} {end}",
            "title": title, "attendees": str(attendees), "project": project}


def commit(time, project, cid="C-1", date=DATE):
    return {"commit_id": cid, "person_id": "E99", "repo": "rtl-core", "timestamp": f"{date} {time}",
            "project": project, "message": "fix tests"}


def job(start, end, project, jid="JOB-1", date=DATE, end_date=None):
    return {"job_id": jid, "person_id": "E99", "project": project, "tool": "logic-sim",
            "start": f"{date} {start}", "end": f"{end_date or date} {end}"}


def day(day_type="working", date=DATE, is_rd=True, contracted_hours=8.0, **sources):
    return Day(person_id="E99", date=date, day_type=day_type, is_rd=is_rd,
               contracted_hours=contracted_hours if day_type == "working" else 0.0, **sources)
