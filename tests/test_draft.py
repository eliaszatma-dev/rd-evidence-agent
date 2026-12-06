"""Drafting: deterministic, cautious, and blind to the answer key."""

import re
from pathlib import Path

import pytest

from src.ledger import ledger
from src.ledger.draft import ROOT, draft_day
from tests.helpers import WBSO, commit, day, ev, job


def drafted(d):
    draft_day(d, WBSO)
    return {b: d.hours(b) for b in ["P1", "P2", "P3", "P9", "non_rd", "unassigned"]}


def test_duplicate_event_counts_once():
    d = day(calendar=[ev("09:00", "11:00", "Focus: x", "P1", eid="EV-1"),
                      ev("09:00", "11:00", "Focus: x", "P1", eid="EV-2")])
    drafted(d)
    assert d.basis["P1"]["calendar"] == 120
    assert any(c == "not counted (duplicate)" for _, _, c in d.evidence)


def test_title_beats_tag():
    h = drafted(day(calendar=[ev("09:00", "10:00", "Interview: candidate", "P1", attendees=3)]))
    assert h["P1"] == 0 and h["non_rd"] >= 1


def test_technical_word_in_title_is_not_a_meeting_type():
    """'training' inside an R&D topic must not make it non-R&D (a real bug we hit)."""
    h = drafted(day(calendar=[ev("09:00", "11:00", "Focus: DDR PHY training sequence", "P1")]))
    assert h["P1"] >= 2


def test_demo_prep_is_p9_even_when_tagged_wbso():
    h = drafted(day(calendar=[ev("09:00", "11:00", "Demo prep: demo script", "P2", attendees=4)]))
    assert h["P9"] == 2 and h["P2"] == 0


def test_project_from_title_when_untagged():
    h = drafted(day(calendar=[ev("09:00", "09:15", "P2 stand-up", "", attendees=6)]))
    assert h["P2"] >= 0.25


def test_no_evidence_means_unassigned_not_rd():
    h = drafted(day())
    assert h["P1"] == h["P2"] == h["P3"] == 0
    assert h["unassigned"] == 7.5 and h["non_rd"] == 0.5


def test_rest_of_day_follows_evidence():
    h = drafted(day(commits=[commit("10:00", "P3")]))
    assert h["P3"] == 7.5


def test_day_off_is_zero_even_with_evidence():
    h = drafted(day("holiday", calendar=[ev("09:00", "12:00", "Focus: x", "P1")]))
    assert sum(h.values()) == 0


def test_never_more_than_contract():
    d = day(calendar=[ev("08:00", "17:00", "Focus: x", "P1"), ev("08:00", "17:00", "Design review: y", "P2", 5)],
            sim_jobs=[job("09:00", "06:00", "P1", end_date="2026-07-02")])
    h = drafted(d)
    assert sum(h.values()) == 8.0
    assert d.evidence_minutes > 8 * 60


@pytest.fixture(scope="module")
def tables():
    return ledger.build()


def test_real_data_never_exceeds_contract(tables):
    days = tables["days"]
    assert (days.drafted_hours <= days.contracted_hours + 1e-9).all()
    assert (days.loc[days.day_type != "working", "drafted_hours"] == 0).all()


def test_every_line_has_evidence_or_a_reason(tables):
    linked = set(tables["evidence"].line_id)
    lines = tables["lines"]
    rd = lines[lines.project.isin(WBSO)]
    unexplained = rd[~rd.line_id.isin(linked)]
    assert len(unexplained) == 0, unexplained.head()


def test_committed_ledger_is_current(tmp_path, tables):
    ledger.write(tables, tmp_path)
    for name in ledger.TABLES:
        committed = ledger.LEDGER / f"{name}.csv"
        assert committed.exists() and committed.read_bytes() == (tmp_path / f"{name}.csv").read_bytes(), \
            f"data/ledger/{name}.csv is stale: run python -m src.ledger"


@pytest.mark.parametrize("path", ["src/ledger/draft.py", "src/ledger/ledger.py",
                                  "src/rules/engine.py", "app/dashboard.py"])
def test_ledger_code_never_reads_the_answer_key(path):
    code = (Path(ROOT) / path).read_text()
    assert not re.search(r"""truth['"/]|['"/]truth|TRUTH|score import|import score""", code), \
        f"{path} must not touch the truth folder or the scorer"
