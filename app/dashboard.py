"""Streamlit dashboard for the R&D Evidence Agent.

Run:  .venv/bin/streamlit run app/dashboard.py

Reads the ledger (data/ledger) and reference data (data/raw) only. It never
shows the answer key: that is used by the scorecard, not by finance.
"""

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.ledger import ledger  # noqa: E402
from src.ledger.draft import RAW  # noqa: E402
from src.rules.engine import load_rules  # noqa: E402

BLUE, INK = "#257de0", "#1f1f1f"

st.set_page_config(page_title="R&D Evidence Agent", layout="wide")
st.title("R&D Evidence Agent: Helio Silicon BV")
st.warning("Fictional company — demo data. No real people or companies.", icon="ℹ️")


@st.cache_data
def load():
    if not (ledger.LEDGER / "days.csv").exists():
        ledger.write(ledger.build())
    t = ledger.load()
    t["people"] = pd.read_csv(RAW / "people.csv", dtype=str)
    t["projects"] = pd.read_csv(RAW / "projects.csv", dtype={"allocated_hours": float})
    return t


t = load()
people = t["people"].set_index("person_id")
rule_text = {r["id"]: r["wording"] for r in load_rules()}
tab_overview, tab_flags, tab_day = st.tabs(["Hours vs allocation", "Flags", "Person-day drill-down"])

# ---------------------------------------------------------------- overview
with tab_overview:
    projects = t["projects"]
    lines = t["lines"]
    wbso = projects[projects.is_wbso]
    drafted = lines.groupby("project").hours.sum()
    review = lines[lines.status == "needs_review"].groupby("project").hours.sum()
    table = pd.DataFrame({
        "Project": wbso.project_id + " — " + wbso.name,
        "id": wbso.project_id,
        "Allocated hours": wbso.allocated_hours,
        "Drafted hours": wbso.project_id.map(drafted).fillna(0).round(1),
        "Of which needs review": wbso.project_id.map(review).fillna(0).round(1),
    })
    table["% of allocation"] = (table["Drafted hours"] / table["Allocated hours"] * 100).round(0)

    c1, c2, c3 = st.columns(3)
    c1.metric("Drafted WBSO hours", f"{table['Drafted hours'].sum():,.0f}")
    c2.metric("Allocated WBSO hours", f"{table['Allocated hours'].sum():,.0f}")
    c3.metric("Person-days needing review", f"{(t['days'].status == 'needs_review').sum():,}")

    st.subheader("Drafted WBSO hours per project")
    st.caption("Blue bar: drafted hours. Black tick: hours applied for (allocation). "
               "P9 is not a WBSO project and is not shown.")
    base = alt.Chart(table).encode(y=alt.Y("id:N", title=None, sort=None, axis=alt.Axis(labelFontSize=13)))
    tooltip = ["Project", "Drafted hours", "Allocated hours", "% of allocation", "Of which needs review"]
    bars = base.mark_bar(color=BLUE, cornerRadiusEnd=4, height=28).encode(
        x=alt.X("Drafted hours:Q", title="Hours"), tooltip=tooltip)
    ticks = base.mark_tick(color=INK, thickness=3, size=40).encode(x="Allocated hours:Q", tooltip=tooltip)
    st.altair_chart((bars + ticks).properties(height=200).configure_axis(gridColor="#e7e7e7"),
                    use_container_width=True)
    st.dataframe(table.drop(columns="id"), hide_index=True, use_container_width=True)

    st.subheader("Other hours")
    other = lines[~lines.project.isin(wbso.project_id)].groupby("project").hours.sum().round(1)
    st.dataframe(other.rename({"P9": "P9 — customer demo (not WBSO)", "non_rd": "Non-R&D",
                               "unassigned": "Unassigned (needs review, not R&D)"})
                 .rename("Hours").to_frame(), use_container_width=True)

# ---------------------------------------------------------------- flags
with tab_flags:
    flags = t["flags"].copy()
    flags["name"] = flags.person_id.map(people.name)
    f1, f2, f3 = st.columns(3)
    rules = f1.multiselect("Rule", sorted(flags.rule_id.unique()),
                           format_func=lambda r: f"{r}: {rule_text.get(r, '')}")
    sev = f2.multiselect("Severity", ["high", "medium"])
    who = f3.multiselect("Person", sorted(flags.name.dropna().unique()))
    shown = flags
    if rules:
        shown = shown[shown.rule_id.isin(rules)]
    if sev:
        shown = shown[shown.severity.isin(sev)]
    if who:
        shown = shown[shown.name.isin(who)]
    st.caption(f"{len(shown):,} of {len(flags):,} flags")
    st.dataframe(shown.groupby(["rule_id", "flag", "severity"]).size().rename("count").reset_index(),
                 hide_index=True)
    st.dataframe(shown[["flag_id", "date", "name", "rule_id", "flag", "severity", "detail"]],
                 hide_index=True, use_container_width=True, height=400)

# ---------------------------------------------------------------- drill-down
with tab_day:
    days = t["days"]
    d1, d2 = st.columns(2)
    first_flagged = list(people.index).index(t["flags"].person_id.min()) if len(t["flags"]) else 0
    pid = d1.selectbox("Person", people.index, index=first_flagged,
                       format_func=lambda p: f"{p} — {people.name[p]}")
    mine = days[days.person_id == pid]
    flagged_dates = set(t["flags"].loc[t["flags"].person_id == pid, "date"])
    only_flagged = d2.toggle("Only days with flags", value=True)
    options = [d for d in mine.date if d in flagged_dates] if only_flagged else list(mine.date)
    if not options:
        st.info("No flagged days for this person. Switch off 'Only days with flags' to see every day.")
    else:
        date = d2.selectbox("Date", options)
        day = mine[mine.date == date].iloc[0]
        st.markdown(f"**{people.name[pid]}** ({people.role[pid]}) — **{date}**, {day.day_type}. "
                    f"Contracted {day.contracted_hours:g}h, drafted {day.drafted_hours:g}h "
                    f"({day.wbso_hours:g}h WBSO). Status: `{day.status}`. "
                    f"Confirmed: {day.confirmed_at or 'not yet'}.")
        st.subheader("Drafted lines")
        L = t["lines"]
        st.dataframe(L[(L.person_id == pid) & (L.date == date)][["line_id", "project", "hours", "status", "basis"]],
                     hide_index=True, use_container_width=True)
        st.subheader("Flags")
        F = t["flags"]
        day_flags = F[(F.person_id == pid) & (F.date == date)]
        if len(day_flags):
            st.dataframe(day_flags[["rule_id", "flag", "severity", "detail"]], hide_index=True,
                         use_container_width=True)
        else:
            st.write("None.")
        st.subheader("Evidence (metadata only)")
        E = t["evidence"]
        st.dataframe(E[(E.person_id == pid) & (E.date == date)]
                     [["source", "source_id", "start", "end", "project_tag", "description", "counted_as", "line_id"]],
                     hide_index=True, use_container_width=True)
