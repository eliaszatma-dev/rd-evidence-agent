"""Rule engine: rules.yaml and the check functions stay in step, and each check fires when it should."""

from src.ledger.draft import draft_day
from src.rules.engine import CHECKS, load_rules, run_rules
from tests.helpers import WBSO, commit, day, ev, job


def flags_for(d, name):
    draft_day(d, WBSO)
    return CHECKS[name](d, WBSO)


def test_rules_file_shape():
    rules = load_rules()
    assert [r["id"] for r in rules] == [f"R{i}" for i in range(1, 9)]
    for r in rules:
        assert r["verified"] is False and r["source_section"] == ""
        assert r["wording"] and r["type"]


def test_every_flag_has_a_check_and_every_check_is_used():
    in_yaml = [f["name"] for r in load_rules() for f in r["flags"]]
    assert sorted(in_yaml) == sorted(CHECKS)


def test_flags_carry_their_rule_id():
    d = day(calendar=[ev("09:00", "10:00", "Interview: candidate", "P1", 3)])
    draft_day(d, WBSO)
    f = run_rules([d], WBSO)
    assert set(zip(f.rule_id, f.flag)) >= {("R6", "non_rd_tagged_rd")}


def test_duplicate_event():
    same = [ev("09:00", "10:00", "Focus: x", "P1", eid="A"), ev("09:00", "10:00", "Focus: x", "P1", eid="B")]
    assert flags_for(day(calendar=same), "duplicate_event")
    assert not flags_for(day(calendar=same[:1]), "duplicate_event")


def test_no_supporting_evidence():
    sat = "2026-07-04"
    block = [ev("10:00", "13:00", "Focus: x", "P1", date=sat)]
    assert flags_for(day("weekend", date=sat, calendar=block), "no_supporting_evidence")
    assert not flags_for(day("weekend", date=sat, calendar=block, commits=[commit("11:00", "P1", date=sat)]),
                         "no_supporting_evidence")


def test_unassigned_time():
    assert flags_for(day(), "unassigned_time")
    assert not flags_for(day(commits=[commit("10:00", "P1")]), "unassigned_time")


def test_late_confirmation():
    assert flags_for(day(confirmed_at=""), "late_confirmation")
    assert flags_for(day(confirmed_at="2026-07-20 16:00"), "late_confirmation")  # 13 working days
    assert not flags_for(day(confirmed_at="2026-07-03 16:00"), "late_confirmation")
    assert not flags_for(day(confirmed_at="", is_rd=False), "late_confirmation")


def test_rd_on_leave():
    block = [ev("09:00", "12:00", "Focus: x", "P1")]
    assert flags_for(day("sick", calendar=block), "rd_on_leave")
    assert not flags_for(day("working", calendar=block), "rd_on_leave")


def test_non_wbso_work():
    assert flags_for(day(calendar=[ev("09:00", "11:00", "Demo prep: demo script", "P1", 4)]), "non_wbso_work")
    assert flags_for(day(calendar=[ev("09:00", "11:00", "Demo prep: demo script", "", 4)]), "non_wbso_work")
    assert not flags_for(day(calendar=[ev("09:00", "11:00", "Demo prep: demo script", "P9", 4)]), "non_wbso_work")


def test_calendar_only_rd():
    block = [ev("09:00", "11:00", "Focus: x", "P1")]
    assert flags_for(day(calendar=block), "calendar_only_rd")
    assert not flags_for(day(calendar=block, commits=[commit("10:00", "P1")]), "calendar_only_rd")


def test_non_rd_tagged_rd():
    assert flags_for(day(calendar=[ev("09:00", "10:00", "All-hands: quarterly update", "P2", 25)]),
                     "non_rd_tagged_rd")
    assert not flags_for(day(calendar=[ev("09:00", "11:00", "Focus: DDR PHY training sequence", "P1")]),
                         "non_rd_tagged_rd")


def test_evidence_exceeds_contract():
    overnight = [job("15:00", "03:00", "P1", end_date="2026-07-02")]
    assert flags_for(day(sim_jobs=overnight), "evidence_exceeds_contract")
    assert not flags_for(day(sim_jobs=[job("09:00", "11:00", "P1")]), "evidence_exceeds_contract")
