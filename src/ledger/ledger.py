"""Build the ledger: draft every day, run the rules, and write the tables to data/ledger.

Like draft.py, this reads data/raw only and never the answer key.
"""

from pathlib import Path

import pandas as pd

from src.ledger.draft import BUCKETS, RAW, ROOT, SOURCES, build_days, load_raw
from src.rules.engine import run_rules

LEDGER = ROOT / "data" / "ledger"
TABLES = ["days", "lines", "evidence", "flags"]


def describe(src: str, row: dict) -> str:
    if src == "calendar":
        return f"{row['title']} ({row['attendees']} attendees)"
    if src == "commits":
        return f"{row['repo']}: {row['message']}"
    if src == "tickets":
        return f"{row['ticket_id']} {row['title']}: {row['from_status']} -> {row['to_status']}"
    if src == "sim_jobs":
        return f"{row['tool']} job"
    return f"{row['lab']} booking"


def basis_text(counter) -> str:
    return "; ".join(f"{round(m / 60, 2):g}h {how}" for how, m in counter.items() if m)


def build(raw_dir: Path = RAW) -> dict[str, pd.DataFrame]:
    days, wbso = build_days(load_raw(raw_dir))
    flags = run_rules(days, wbso)
    flagged = set(zip(flags.person_id, flags.date))

    day_rows, lines, evidence = [], [], []
    for day in days:
        key = (day.person_id, day.date)
        status = "needs_review" if key in flagged else "drafted"
        line_ids = {}
        for b in BUCKETS:
            if day.minutes[b] > 0:
                line_ids[b] = f"L-{len(lines) + 1:06d}"
                lines.append({
                    "line_id": line_ids[b], "person_id": day.person_id, "date": day.date, "project": b,
                    "hours": day.hours(b), "status": "needs_review" if b == "unassigned" else status,
                    "basis": basis_text(day.basis[b]),
                })
        for src, row, counted_as in day.evidence:
            id_col, time_col = SOURCES[src]
            evidence.append({
                "person_id": day.person_id, "date": day.date, "line_id": line_ids.get(counted_as, ""),
                "source": src, "source_id": row[id_col], "start": row[time_col], "end": row.get("end", ""),
                "project_tag": row["project"], "description": describe(src, row), "counted_as": counted_as,
            })
        day_rows.append({
            "person_id": day.person_id, "date": day.date, "day_type": day.day_type,
            "contracted_hours": day.contracted_hours,
            "drafted_hours": round(sum(day.minutes.values()) / 60, 2),
            "wbso_hours": round(sum(day.minutes[p] for p in wbso) / 60, 2),
            "status": status, "confirmed_at": day.confirmed_at,
        })
    return {"days": pd.DataFrame(day_rows), "lines": pd.DataFrame(lines),
            "evidence": pd.DataFrame(evidence), "flags": flags}


def write(tables: dict[str, pd.DataFrame], out: Path = LEDGER) -> None:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name in TABLES:
        tables[name].to_csv(out / f"{name}.csv", index=False, lineterminator="\n")


def load(folder: Path = LEDGER) -> dict[str, pd.DataFrame]:
    return {n: pd.read_csv(Path(folder) / f"{n}.csv", dtype={"date": str}, keep_default_na=False)
            for n in TABLES}
