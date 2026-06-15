"""
Unit tests for the deterministic rules engine.

Each test pins down ONE behavior. If a test breaks, you know exactly which
rule changed. Complements eval_runner.py which tests end-to-end scenarios.

Run from project root:
    pytest tests/
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import Claim, SubmittedDocument, ExtractedDocument, DecisionStatus
from policy import Policy
from trace import Tracer
from decision import make_decision


def _policy() -> Policy:
    return Policy.load("policy_terms.json")


def _make_claim(category="CONSULTATION", member_id="EMP001",
                amount=1500.0, treatment_date="2024-11-01",
                hospital=None, claims_history=None,
                simulate_failure=False) -> Claim:
    return Claim(
        claim_id="TEST_CLAIM",
        member_id=member_id,
        policy_id="POL-PLUM-2024-001",
        claim_category=category,
        treatment_date=treatment_date,
        claimed_amount=amount,
        documents=[SubmittedDocument(file_id="F1", actual_type="PRESCRIPTION")],
        hospital_name=hospital,
        claims_history=claims_history or [],
        submitted_at=treatment_date,
        simulate_component_failure=simulate_failure,
    )


def _ed(diagnosis=None, treatment=None, line_items=None,
        hospital_name=None, total_amount=None) -> ExtractedDocument:
    return ExtractedDocument(
        file_id="F1", detected_type="PRESCRIPTION", declared_type="PRESCRIPTION",
        quality="GOOD", diagnosis=diagnosis, treatment=treatment,
        line_items=line_items or [], hospital_name=hospital_name,
        total_amount=total_amount,
    )


# ---- Clean consultation approvals ----

def test_clean_consultation_applies_copay():
    """₹1500 * (1 - 0.10) = ₹1350 — copay only, no network discount."""
    p = _policy()
    claim = _make_claim(amount=1500.0)
    docs = [_ed(diagnosis="Viral Fever")]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.status == DecisionStatus.APPROVED.value
    assert decision.approved_amount == 1350.0


def test_network_hospital_discount_then_copay():
    """Apollo + ₹4500 → 20% discount → ₹3600 → 10% copay → ₹3240."""
    p = _policy()
    claim = _make_claim(amount=4500.0, hospital="Apollo Hospitals")
    docs = [_ed(diagnosis="Viral Fever")]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.status == DecisionStatus.APPROVED.value
    assert decision.approved_amount == 3240.0


# ---- Waiting period checks ----

def test_specific_waiting_period_blocks_diabetes():
    """EMP005 joined 2024-09-01; diabetes WP is 90 days; 44 days in → reject."""
    p = _policy()
    claim = _make_claim(member_id="EMP005", treatment_date="2024-10-15", amount=800.0)
    docs = [_ed(diagnosis="Type 2 Diabetes")]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.status == DecisionStatus.REJECTED.value
    assert "WAITING_PERIOD" in decision.reasons


def test_word_boundary_keyword_matching():
    """'Lumbar Disc Herniation' must NOT match the 'hernia' waiting-period keyword."""
    p = _policy()
    claim = _make_claim(member_id="EMP007", treatment_date="2024-11-02",
                        category="DIAGNOSTIC", amount=15000.0)
    docs = [_ed(diagnosis="Suspected Lumbar Disc Herniation",
                line_items=[{"description": "MRI Lumbar Spine", "amount": 15000}])]
    decision = make_decision(claim, docs, p, Tracer())
    # Should fail on PRE_AUTH (MRI > 10k without auth), NOT on a herniation/hernia waiting period
    assert decision.status == DecisionStatus.REJECTED.value
    assert "PRE_AUTH_MISSING" in decision.reasons


# ---- Exclusions ----

def test_morbid_obesity_excluded_before_waiting_period():
    """Exclusions are permanent — they must take precedence over waiting periods."""
    p = _policy()
    claim = _make_claim(member_id="EMP009", treatment_date="2024-10-18", amount=85000.0)
    docs = [_ed(diagnosis="Morbid Obesity", treatment="Bariatric surgery consultation")]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.status == DecisionStatus.REJECTED.value
    assert "EXCLUDED_CONDITION" in decision.reasons
    assert decision.confidence_score > 0.9


# ---- Per-claim limit ----

def test_per_claim_limit_applies_to_consultation():
    """₹7500 consultation > ₹5000 limit → rejected."""
    p = _policy()
    claim = _make_claim(category="CONSULTATION", amount=7500.0,
                        member_id="EMP003", treatment_date="2024-10-20")
    docs = [_ed(diagnosis="Gastroenteritis")]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.status == DecisionStatus.REJECTED.value
    assert "PER_CLAIM_EXCEEDED" in decision.reasons


def test_per_claim_limit_does_not_apply_to_dental():
    """Per-claim limit is consultation-only by design (see ARCHITECTURE.md A)."""
    p = _policy()
    claim = _make_claim(category="DENTAL", amount=12000.0,
                        member_id="EMP002", treatment_date="2024-10-15")
    docs = [_ed(diagnosis="Tooth pain",
                line_items=[
                    {"description": "Root Canal Treatment", "amount": 8000},
                    {"description": "Teeth Whitening", "amount": 4000},
                ])]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.status == DecisionStatus.PARTIAL.value
    assert decision.approved_amount == 8000.0


# ---- Pre-authorisation ----

def test_mri_above_threshold_requires_pre_auth():
    """DIAGNOSTIC + MRI + amount > 10000 → must have pre-auth."""
    p = _policy()
    claim = _make_claim(category="DIAGNOSTIC", amount=15000.0,
                        member_id="EMP007", treatment_date="2024-11-02")
    docs = [_ed(diagnosis="Suspected Lumbar Disc Herniation",
                line_items=[{"description": "MRI Lumbar Spine", "amount": 15000}])]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.status == DecisionStatus.REJECTED.value
    assert "PRE_AUTH_MISSING" in decision.reasons


# ---- Fraud signals ----

def test_same_day_claim_limit_triggers_manual_review():
    """4th same-day claim crosses the 2-per-day limit → MANUAL_REVIEW."""
    p = _policy()
    claim = _make_claim(
        amount=4800.0,
        member_id="EMP008", treatment_date="2024-10-30",
        claims_history=[
            {"claim_id": "C1", "date": "2024-10-30", "amount": 800},
            {"claim_id": "C2", "date": "2024-10-30", "amount": 1200},
            {"claim_id": "C3", "date": "2024-10-30", "amount": 950},
        ],
    )
    docs = [_ed(diagnosis="Viral Fever")]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.status == DecisionStatus.MANUAL_REVIEW.value
    assert any("SAME_DAY" in s for s in decision.fraud_signals)


# ---- Confidence ----

def test_clean_approval_floors_confidence_above_85():
    """A clean approval shouldn't have confidence below 0.85."""
    p = _policy()
    claim = _make_claim(amount=1500.0)
    docs = [_ed(diagnosis="Viral Fever")]
    decision = make_decision(claim, docs, p, Tracer())
    assert decision.confidence_score >= 0.85
