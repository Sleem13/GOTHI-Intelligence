"""Phase 1A tests for C01, C02, C13, C19, C24, and C01-C24 policy abstention."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest

from backend.gothi.institutional_policies import (
    CONFLICT_REGISTRY,
    compute_pct_change,
    evaluate_policy_gate,
    evaluate_significant_change,
    resolve_comparison_policies,
    resolve_presentation_profile,
    round_half_up,
)
from backend.gothi.storage import SqliteRuns


def test_c19_decimal_round_half_up_and_explicit_baseline_conflict() -> None:
    assert round_half_up("76.345", 2) == Decimal("76.35")
    assert round_half_up("76.344", 2) == Decimal("76.34")

    # Baseline 79.996 rounds to 80.00; unrounded vs rounded baseline yield different pct changes!
    unresolved = compute_pct_change("100", "79.996", decimals=2, round_baseline_before_pct_change=None)
    assert unresolved.current_unrounded == "100"
    assert unresolved.baseline_unrounded == "79.996"
    assert unresolved.baseline_rounded == "80.00"
    assert unresolved.rounding_conflict_unresolved is True
    assert unresolved.values_diverge is True
    assert unresolved.pct_change_from_unrounded_baseline == "25.01"
    assert unresolved.pct_change_from_rounded_baseline == "25.00"
    assert unresolved.conflict_notice_en is not None and "C19" in unresolved.conflict_notice_en

    # Explicit resolution modes
    pre_rounded = compute_pct_change("100", "79.996", decimals=2, round_baseline_before_pct_change=True)
    assert pre_rounded.pct_change == "25.00"
    assert pre_rounded.rounding_conflict_unresolved is False

    unrounded = compute_pct_change("100", "79.996", decimals=2, round_baseline_before_pct_change=False)
    assert unrounded.pct_change == "25.01"
    assert unrounded.rounding_conflict_unresolved is False

    zero_den = compute_pct_change("50", "0")
    assert zero_den.zero_denominator is True
    assert zero_den.pct_change is None


def test_c01_configurable_significant_change_and_c02_effective_date_policies(tmp_path: Path) -> None:
    sig_ge_25 = evaluate_significant_change("25.00", threshold_pct="25", operator=">=")
    assert sig_ge_25.meets_threshold is True
    assert sig_ge_25.official_active is False
    assert sig_ge_25.policy_status == "provisional_synthetic"

    sig_gt_25 = evaluate_significant_change("25.00", threshold_pct="25", operator=">")
    assert sig_gt_25.meets_threshold is False

    store = SqliteRuns(tmp_path / "policies.sqlite3")
    store.migrate()
    with store.transaction() as db:
        routine_h1 = resolve_comparison_policies(db, effective_date="2026-03-01", purpose="routine_significant_change")
        assert [p.policy_id for p in routine_h1] == ["POL-C02-BASELINE-ROUTINE"]

        achieve_h1 = resolve_comparison_policies(db, effective_date="2026-03-01", purpose="achievement_classification")
        assert achieve_h1 == ()

        achieve_h2 = resolve_comparison_policies(db, effective_date="2026-10-01", purpose="achievement_classification")
        assert len(achieve_h2) == 1
        assert achieve_h2[0].policy_id == "POL-C02-H1-2026-CANDIDATE"
        assert achieve_h2[0].status == "candidate"
        assert achieve_h2[0].config["official_active"] is False


def test_c13_c24_presentation_and_c01_c24_policy_gate(tmp_path: Path) -> None:
    analyst = resolve_presentation_profile(profile_id="analyst_white_gold")
    assert analyst.palette["accent"] == "#B89A50"
    assert [c["label_ar"] for c in analyst.categories] == [
        "الملاحظات الهامة والعاجلة",
        "الملاحظات المزمنة",
        "الملاحظات الهامة وغير العاجلة",
        "الإيجابيات",
    ]

    official_bw = resolve_presentation_profile(profile_id="official_black_only")
    assert official_bw.palette == {"background": "#FFFFFF", "ink": "#000000", "border": "#000000", "accent": "#000000"}

    with pytest.raises(ValueError, match="Legacy terminology profiles"):
        resolve_presentation_profile(terminology_profile="legacy_opt_in", legacy_profile_approved=False)

    assert len(CONFLICT_REGISTRY) == 24
    assert {c.code for c in CONFLICT_REGISTRY} == {f"C{i:02d}" for i in range(1, 25)}

    store = SqliteRuns(tmp_path / "gate.sqlite3")
    store.migrate()
    with store.transaction() as db:
        syn_gate = evaluate_policy_gate(["C01", "C02", "C19", "C24"], mode="synthetic", db=db)
        assert syn_gate.allowed is True
        assert set(syn_gate.unresolved_conflicts) == {"C01", "C02", "C19"}

        off_gate = evaluate_policy_gate(["C01", "C02", "C19", "C24"], mode="official", db=db)
        assert off_gate.allowed is False
        assert off_gate.abstain_reason == "unresolved_institutional_policy"
        assert set(off_gate.blocking_conflicts) == {"C01", "C02", "C19"}

        # C24 alone is owner-approved via ADR-028
        c24_only = evaluate_policy_gate(["C24"], mode="official", db=db)
        assert c24_only.allowed is True
