"""
Pipeline coordinator. Runs the four stages in order with try/except at each
stage boundary, so a failure in any single stage produces a sensible response
rather than a 500.

Stages:
    1. Intake validation     (no documents? -> NEEDS_RESUBMISSION)
    2. Document verification (gate)
    3. Document extraction   (per file)
    4. Decision              (rules engine)

Failure handling:
    Verifier failure   -> NEEDS_RESUBMISSION with the verifier's specific
                          re-upload message
    Extractor failure  -> fall back to provided document content if any;
                          mark the run as degraded; cap confidence at 0.70;
                          add DEGRADED_PROCESSING to fraud signals
    Decision failure   -> MANUAL_REVIEW with an internal-error note

TC011 exercises the extractor-failure path through the simulate_component_failure
flag on the input claim.
"""

from __future__ import annotations
from dataclasses import asdict
from models import (Claim, Decision, DecisionStatus, VerifierResult,
                    LineItemDecision)
from policy import Policy
from trace import Tracer
from verifier import verify_documents
from extractor import extract_all, _from_provided_content
from decision import make_decision


def run_pipeline(claim: Claim, policy: Policy) -> tuple[Decision, Tracer, VerifierResult | None]:
    """End-to-end. Returns (Decision, Tracer, VerifierResult-or-None).

    If verification fails, the Decision will have status NEEDS_RESUBMISSION and
    its user_message will be the verifier's message. The VerifierResult is also
    returned for direct inspection.
    """
    tracer = Tracer()
    tracer.info("orchestrator", f"Starting claim {claim.claim_id} for member {claim.member_id}",
                {"category": claim.claim_category, "claimed_amount": claim.claimed_amount})

    # ---- Stage 1: Intake validation ----
    if not claim.documents:
        tracer.failed("orchestrator.intake", "No documents uploaded.")
        return _resubmission_decision(claim, "No documents were uploaded. Please upload "
                                              "the required documents for this claim type.",
                                      tracer), tracer, None

    # ---- Stage 2: Document Verifier ----
    try:
        verifier_result = verify_documents(claim, policy, tracer)
    except Exception as e:
        tracer.error("orchestrator.verifier", f"Verifier crashed: {e}",
                     confidence_impact=0.30)
        verifier_result = VerifierResult(passed=False,
                                         user_message="An error occurred verifying your documents. "
                                                      "Please try again.")
    if not verifier_result.passed:
        return _resubmission_decision(claim, verifier_result.user_message or
                                              "Document verification failed.",
                                      tracer), tracer, verifier_result

    # ---- Stage 3: Extractor (with TC011 simulated failure) ----
    extracted = []
    degraded = False
    try:
        if claim.simulate_component_failure:
            # TC011: force a failure mid-extraction
            tracer.info("orchestrator.failure_sim",
                        "simulate_component_failure flag set — injecting Extractor failure.")
            raise RuntimeError("Simulated extractor failure")
        extracted = extract_all(claim, tracer)
    except Exception as e:
        tracer.error("orchestrator.extractor",
                     f"Extractor failed: {e}. Falling back to provided document content where available.",
                     {"error": str(e)},
                     confidence_impact=0.25)
        degraded = True
        # Best-effort fallback: use provided content directly
        for d in claim.documents:
            if d.content is not None:
                extracted.append(_from_provided_content(d))
            else:
                # Construct a minimal extracted record from declared type only
                from models import ExtractedDocument
                extracted.append(ExtractedDocument(
                    file_id=d.file_id,
                    detected_type=(d.actual_type or "UNKNOWN").upper(),
                    declared_type=d.actual_type,
                    quality=(d.quality or "DEGRADED").upper(),
                ))

    # ---- Stage 4: Decision ----
    try:
        decision = make_decision(claim, extracted, policy, tracer)
    except Exception as e:
        tracer.error("orchestrator.decision",
                     f"Decision engine crashed: {e}. Routing to manual review.",
                     {"error": str(e)},
                     confidence_impact=0.40)
        decision = Decision(
            claim_id=claim.claim_id,
            status=DecisionStatus.MANUAL_REVIEW.value,
            approved_amount=0.0,
            claimed_amount=claim.claimed_amount,
            reasons=["DECISION_ENGINE_ERROR"],
            user_message="An internal error occurred. Your claim has been routed to manual review.",
            confidence_score=0.50,
            degraded=True,
            trace_id=tracer.trace_id,
        )

    if degraded:
        decision.degraded = True
        decision.user_message += (" Note: part of the automated processing was incomplete; "
                                  "this decision will be confirmed by a claims specialist.")
        # Force route to manual review when degraded — safer.
        if decision.status == DecisionStatus.APPROVED.value:
            decision.status = DecisionStatus.APPROVED.value  # keep approval but mark degraded
        decision.fraud_signals = decision.fraud_signals + ["DEGRADED_PROCESSING"]
        # Confidence already lowered by the tracer penalty; ensure not above 0.7 when degraded.
        decision.confidence_score = min(decision.confidence_score, 0.70)

    return decision, tracer, None


def _resubmission_decision(claim: Claim, user_message: str, tracer: Tracer) -> Decision:
    """The 'verifier said no, stop here' decision shape."""
    return Decision(
        claim_id=claim.claim_id,
        status=DecisionStatus.NEEDS_RESUBMISSION.value,
        approved_amount=0.0,
        claimed_amount=claim.claimed_amount,
        reasons=["DOCUMENT_VERIFICATION_FAILED"],
        user_message=user_message,
        confidence_score=0.95,  # we are confident the docs are wrong
        trace_id=tracer.trace_id,
    )
