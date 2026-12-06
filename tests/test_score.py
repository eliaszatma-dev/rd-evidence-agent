"""Scorer: tolerance, trap matching and the never-inflate guards."""

import pandas as pd
import pytest

from src.ledger import ledger
from src.ledger.score import WBSO, load_truth, score


def truth_row(pid, date, **hours):
    row = {"person_id": pid, "date": date, "P1": 0.0, "P2": 0.0, "P3": 0.0, "P9": 0.0, "non_rd": 0.0}
    return {**row, **hours}


def line(pid, date, project, hours):
    return {"person_id": pid, "date": date, "project": project, "hours": hours}


TRUTH = pd.DataFrame([truth_row("E1", "2026-07-01", P1=7.5, non_rd=0.5),
                      truth_row("E1", "2026-07-02", P2=7.0, non_rd=1.0)])
TRAPS = pd.DataFrame([{"person_id": "E1", "date": "2026-07-02", "trap_type": "duplicate_event"}])
NO_FLAGS = pd.DataFrame(columns=["person_id", "date", "rule_id", "flag"])


def test_within_tolerance_counts_as_correct():
    lines = pd.DataFrame([line("E1", "2026-07-01", "P1", 7.1), line("E1", "2026-07-01", "non_rd", 0.9),
                          line("E1", "2026-07-02", "P2", 5.0), line("E1", "2026-07-02", "non_rd", 3.0)])
    s = score(lines, NO_FLAGS, TRUTH, TRAPS)
    assert s["all_within"] == 0.5 and s["wbso_within"] == 0.5
    assert s["under_claimed_days"] == 1 and s["over_claimed_days"] == 0


def test_unassigned_is_compared_with_non_rd():
    lines = pd.DataFrame([line("E1", "2026-07-01", "P1", 7.5), line("E1", "2026-07-01", "unassigned", 0.5),
                          line("E1", "2026-07-02", "P2", 7.0), line("E1", "2026-07-02", "non_rd", 1.0)])
    assert score(lines, NO_FLAGS, TRUTH, TRAPS)["all_within"] == 1.0


def test_trap_caught_only_by_the_expected_flag():
    lines = pd.DataFrame([line("E1", "2026-07-01", "P1", 7.5)])
    wrong = pd.DataFrame([{"person_id": "E1", "date": "2026-07-02", "rule_id": "R5", "flag": "calendar_only_rd"}])
    right = pd.DataFrame([{"person_id": "E1", "date": "2026-07-02", "rule_id": "R1", "flag": "duplicate_event"}])
    assert score(lines, wrong, TRUTH, TRAPS)["traps_caught"] == 0
    assert score(lines, right, TRUTH, TRAPS)["traps_caught"] == 1


def test_over_claim_is_counted():
    lines = pd.DataFrame([line("E1", "2026-07-01", "P1", 8.0), line("E1", "2026-07-02", "P2", 8.0)])
    assert score(lines, NO_FLAGS, TRUTH, TRAPS)["over_claimed_days"] == 1


# ---- acceptance on the real (fictional) dataset

@pytest.fixture(scope="module")
def real():
    t = ledger.build()
    truth, traps = load_truth()
    return score(t["lines"], t["flags"], truth, traps)


def test_all_planted_traps_are_caught(real):
    assert real["traps_caught"] == real["traps_planted"] == 165


def test_never_inflates(real):
    """No day's WBSO total is over-claimed, and the period total never exceeds the truth.

    Hours can still land on the wrong WBSO project (a known limit of rules-only
    drafting), so each project is allowed at most 2% above its true total.
    """
    assert real["over_claimed_days"] == 0
    totals = real["totals"].loc[WBSO]
    assert totals.drafted.sum() <= totals.true.sum() + 1e-6
    assert (totals.drafted <= totals.true * 1.02).all()


def test_accuracy_does_not_regress(real):
    assert real["all_within"] >= 0.90
    assert real["wbso_within"] >= 0.95
