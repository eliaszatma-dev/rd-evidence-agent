"""Score the drafted ledger against the ground truth.

This is the ONLY code allowed to read data/truth. It exists because our
company is fictional: we know the right answer and can measure ourselves.
"""

from pathlib import Path

import pandas as pd

from src.ledger.draft import ROOT

TRUTH = ROOT / "data" / "truth"
TOLERANCE = 0.5  # hours
WBSO = ["P1", "P2", "P3"]

# Which flag should catch each planted trap.
TRAP_FLAG = {
    "leave_with_rd": "rd_on_leave",
    "non_rd_tagged_rd": "non_rd_tagged_rd",
    "p9_mixed": "non_wbso_work",
    "missing_confirmation": "late_confirmation",
    "duplicate_event": "duplicate_event",
    "over_contracted": "evidence_exceeds_contract",
    "weekend_no_evidence": "no_supporting_evidence",
}


def load_truth(folder: Path = TRUTH) -> tuple[pd.DataFrame, pd.DataFrame]:
    return (pd.read_csv(Path(folder) / "truth_daily.csv", dtype={"date": str}),
            pd.read_csv(Path(folder) / "traps.csv", dtype={"date": str}))


def compare(lines: pd.DataFrame, truth: pd.DataFrame) -> pd.DataFrame:
    """One row per truth person-day with true and drafted hours side by side."""
    draft = (lines.pivot_table(index=["person_id", "date"], columns="project", values="hours",
                               aggfunc="sum", fill_value=0)
             .reindex(columns=WBSO + ["P9", "non_rd", "unassigned"], fill_value=0)
             .add_prefix("draft_").reset_index())
    m = truth.merge(draft, on=["person_id", "date"], how="left").fillna(
        {c: 0 for c in draft.columns if c.startswith("draft_")})
    m["true_wbso"] = m[WBSO].sum(axis=1)
    m["draft_wbso"] = m[[f"draft_{p}" for p in WBSO]].sum(axis=1)
    # Unassigned time is not R&D, so it is compared with the true non-R&D hours.
    m["draft_not_rd"] = m.draft_non_rd + m.draft_unassigned
    ok = (m.true_wbso - m.draft_wbso).abs() <= TOLERANCE
    m["wbso_ok"] = ok
    for p in WBSO + ["P9"]:
        ok &= (m[p] - m[f"draft_{p}"]).abs() <= TOLERANCE
    ok &= (m.non_rd - m.draft_not_rd).abs() <= TOLERANCE
    m["all_ok"] = ok
    return m


def score(lines: pd.DataFrame, flags: pd.DataFrame, truth: pd.DataFrame, traps: pd.DataFrame) -> dict:
    m = compare(lines, truth)
    raised = set(zip(flags.person_id, flags.date, flags.flag))
    traps = traps.assign(caught=[(p, d, TRAP_FLAG[t]) in raised
                                 for p, d, t in zip(traps.person_id, traps.date, traps.trap_type)])
    trap_days = set(zip(traps.person_id, traps.date))
    other = flags[pd.Series([k not in trap_days for k in zip(flags.person_id, flags.date)],
                            index=flags.index, dtype=bool)]
    totals = pd.DataFrame({
        "true": [m[p].sum() for p in WBSO + ["P9"]],
        "drafted": [m[f"draft_{p}"].sum() for p in WBSO + ["P9"]],
    }, index=WBSO + ["P9"])
    return {
        "person_days": len(m),
        "all_within": m.all_ok.mean(),
        "wbso_within": m.wbso_ok.mean(),
        "traps": traps.groupby("trap_type").caught.agg(planted="size", caught="sum"),
        "traps_caught": int(traps.caught.sum()),
        "traps_planted": len(traps),
        "flags_on_other_days": other.groupby(["rule_id", "flag"]).size(),
        "totals": totals,
        "over_claimed_days": int((m.draft_wbso > m.true_wbso + TOLERANCE).sum()),
        "under_claimed_days": int((m.draft_wbso < m.true_wbso - TOLERANCE).sum()),
        "project_days_over": int(sum((m[f"draft_{p}"] > m[p] + TOLERANCE).sum() for p in WBSO)),
        "comparison": m,
    }


def format_scorecard(s: dict) -> str:
    out = [
        "SCORECARD - drafts vs ground truth (fictional data)",
        "=" * 52,
        f"Person-days scored:                 {s['person_days']:,}",
        f"Every bucket within {TOLERANCE}h:          {s['all_within']:.1%}",
        f"WBSO total within {TOLERANCE}h:            {s['wbso_within']:.1%}",
        "",
        f"Traps caught by the expected rule:  {s['traps_caught']} of {s['traps_planted']}",
    ]
    for t, r in s["traps"].iterrows():
        out.append(f"  {t:<24}{int(r.caught):>3} / {int(r.planted)}")
    out += ["", "Flags on days with no planted trap (to review or tune):"]
    for (rule, flag), n in s["flags_on_other_days"].items():
        out.append(f"  {rule} {flag:<28}{n:>4}")
    out += ["", "Hours: drafted vs true (never inflate):"]
    for p, r in s["totals"].iterrows():
        out.append(f"  {p}  drafted {r.drafted:>8,.1f}h   true {r.true:>8,.1f}h   "
                   f"diff {r.drafted - r.true:>+7.1f}h")
    t = s["totals"].loc[WBSO].sum()
    out.append(f"  WBSO drafted {t.drafted:,.1f}h vs true {t.true:,.1f}h ({t.drafted / t.true - 1:+.1%})")
    out.append(f"  Days over-claimed by more than {TOLERANCE}h: {s['over_claimed_days']}; "
               f"under-claimed: {s['under_claimed_days']}")
    out.append(f"  Project-days drafted more than {TOLERANCE}h above the truth: {s['project_days_over']} "
               "(hours put on the wrong WBSO project)")
    return "\n".join(out)
