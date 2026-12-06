"""Phase 1 acceptance checks for the fictional company generator."""

from pathlib import Path

import pandas as pd
import pytest

from src.generate import company as C
from src.generate.generate import RAW_TABLES, ROOT, TRUTH_TABLES, generate, working_days, write

ALL_FILES = [f"raw/{n}.csv" for n in RAW_TABLES] + [f"truth/{n}.csv" for n in TRUTH_TABLES]

# The trap types named in CLAUDE.md, in our own short names.
EXPECTED_TRAP_TYPES = {
    "leave_with_rd", "non_rd_tagged_rd", "p9_mixed", "missing_confirmation",
    "duplicate_event", "over_contracted", "weekend_no_evidence",
}


@pytest.fixture(scope="module")
def tables():
    return generate()


def test_reproducible(tmp_path):
    """Two separate runs write byte-identical files."""
    write(generate(), tmp_path / "a")
    write(generate(), tmp_path / "b")
    for f in ALL_FILES:
        a = (tmp_path / "a" / "data" / f).read_bytes()
        b = (tmp_path / "b" / "data" / f).read_bytes()
        assert a == b, f"{f} differs between runs"


def test_committed_data_is_current(tmp_path):
    """The CSVs in data/ match what the generator produces now."""
    write(generate(), tmp_path)
    for f in ALL_FILES:
        committed = Path(ROOT) / "data" / f
        assert committed.exists(), f"{f} missing: run python -m src.generate"
        assert committed.read_bytes() == (tmp_path / "data" / f).read_bytes(), \
            f"{f} is stale: run python -m src.generate"


def test_every_trap_type_has_expected_count(tables):
    counts = tables["traps"].trap_type.value_counts().to_dict()
    assert set(C.TRAP_COUNTS) == EXPECTED_TRAP_TYPES
    assert counts == C.TRAP_COUNTS


def test_traps_are_about_five_percent(tables):
    person_days = len(tables["people"]) * len(working_days())
    assert 0.04 <= len(tables["traps"]) / person_days <= 0.06


def test_one_trap_per_person_day_and_each_has_a_truth_row(tables):
    traps, truth = tables["traps"], tables["truth_daily"]
    assert not traps.duplicated(["person_id", "date"]).any()
    keys = set(zip(truth.person_id, truth.date))
    assert all(k in keys for k in zip(traps.person_id, traps.date))


def test_true_hours_never_exceed_contracted(tables):
    t = tables["truth_daily"]
    assert (t.worked_hours <= t.contracted_hours + 1e-9).all()


def test_truth_parts_add_up(tables):
    t = tables["truth_daily"]
    parts = t[["P1", "P2", "P3", "P9", "non_rd"]].sum(axis=1)
    assert ((parts - t.worked_hours).abs() < 0.02).all()


def test_no_work_on_leave_weekends_or_holidays(tables):
    t = tables["truth_daily"]
    off = t[t.day_type != "working"]
    assert (off.worked_hours == 0).all()
    # Every working person-day has exactly one row: worked, holiday or sick.
    assert t.day_type.isin(["working", "holiday", "sick"]).sum() == len(tables["people"]) * len(working_days())
    # Christmas Day (the only weekday public holiday) has one row per person.
    assert (t.day_type == "public_holiday").sum() == len(tables["people"])


def test_non_rd_staff_have_no_rd_hours(tables):
    t = tables["truth_daily"].merge(tables["people"], on="person_id")
    assert (t[~t.is_rd][C.WBSO_PROJECTS].sum(axis=1) == 0).all()


def test_traps_leave_evidence(tables):
    """Spot-check that each trap really planted something misleading."""
    traps, cal = tables["traps"], tables["calendar"]
    cal = cal.assign(date=cal.start.str[:10])

    for _, tr in traps[traps.trap_type.isin(["leave_with_rd", "weekend_no_evidence"])].iterrows():
        day = cal[(cal.person_id == tr.person_id) & (cal.date == tr.date)]
        assert day.project.isin(C.WBSO_PROJECTS).any()

    for _, tr in traps[traps.trap_type == "duplicate_event"].iterrows():
        day = cal[(cal.person_id == tr.person_id) & (cal.date == tr.date)]
        assert day.duplicated(["start", "end", "title", "project"]).any()

    conf = tables["confirmations"]
    for _, tr in traps[traps.trap_type == "missing_confirmation"].iterrows():
        row = conf[(conf.person_id == tr.person_id) & (conf.date == tr.date)]
        if len(row):
            deadline = pd.bdate_range(tr.date, periods=C.CONFIRMATION_DEADLINE_WORKING_DAYS + 1)[-1]
            assert pd.Timestamp(row.confirmed_at.iloc[0]).normalize() > deadline


def test_no_real_secrets_or_personal_emails_in_data():
    """Data is metadata only: no email addresses anywhere."""
    for f in ALL_FILES:
        assert "@" not in (Path(ROOT) / "data" / f).read_text()
