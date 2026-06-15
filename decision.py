"""
The decision engine. Given a claim plus its extracted documents plus the policy,
return a Decision. This function is pure: no I/O, no randomness, no LLM calls.

Eleven checks run in order. Each one can pass (continue), short-circuit into a
rejection, or surface a fraud signal that will route the claim to manual
review at the end.

  1.  Member exists
  2.  Submission deadline                (claim too old)
  3.  Minimum claim amount               (below 500)
  4.  Initial waiting period             (member too new for any claim)
  5.  Exclusions                         (treatment never covered; TC012)
  6.  Specific waiting periods           (covered eventually, not yet; TC005)
  7.  Pre-authorisation                  (MRI/CT/PET above threshold; TC007)
  8.  Per-claim limit (consultation)     (TC008)
  9.  Line-item adjudication             (filter excluded procedures; TC006)
  10. Fraud signals                      (TC009)
  11. Financial calculation              (network discount, then co-pay; TC010)

A few assumptions baked into this order (full reasoning is in ARCHITECTURE.md):

  - per_claim_limit applies only to CONSULTATION. TC006 approves dental at 8000
    (above the 5000 limit) and TC008 rejects consultation at 7500. The only
    reading consistent with both is consultation-only.
  - opd_categories.<x>.sub_limit is logged but not enforced. TC010 expects
    3240 on a consultation while the consultation sub_limit is 2000.
  - Exclusions go before specific waiting periods. Exclusions are permanent;
    saying "you'll be eligible in 165 days" for an excluded condition would
    be misleading.
"""

from __future__ import annotations
from models import (Claim, ExtractedDocument, Decision, DecisionStatus,
                    LineItemDecision)
from policy import Policy, days_between, add_days
from trace import Tracer
from datetime import datetime


# ---- Helpers ----

def _collect_text(docs: list[ExtractedDocument]) -> str:
    """All text fields concatenated, lowercased, for exclusion matching."""
    bits = []
    for d in docs:
        for v in (d.diagnosis, d.treatment, d.hospital_name):
            if v:
                bits.append(v.lower())
        for li in d.line_items or []:
            if li.get("description"):
                bits.append(li["description"].lower())
    return " | ".join(bits)


WAITING_PERIOD_KEYWORDS = {
    "diabetes":          ["diabetes", "diabetic", "t2dm", "t1dm", "dm mellitus"],
    "hypertension":      ["hypertension", "htn"],
    "thyroid_disorders": ["thyroid", "hypothyroid", "hyperthyroid"],
    "joint_replacement": ["joint replacement", "arthroplasty"],
    "maternity":         ["pregnancy", "maternity", "delivery"],
    "mental_health":     ["depression", "anxiety", "bipolar", "schizophrenia", "mental"],
    "obesity_treatment": ["obesity", "morbid obesity", "bariatric"],
    "hernia":            ["hernia"],
    "cataract":          ["cataract"],
}

EXCLUSION_KEYWORDS = {
    "obesity":           "Obesity and weight loss programs",
    "bariatric":         "Bariatric surgery",
    "morbid obesity":    "Obesity and weight loss programs",
    "weight loss":       "Obesity and weight loss programs",
    "diet plan":         "Obesity and weight loss programs",
    "diet and nutrition program": "Obesity and weight loss programs",
    "cosmetic":          "Cosmetic or aesthetic procedures",
    "aesthetic":         "Cosmetic or aesthetic procedures",
    "infertility":       "Infertility and assisted reproduction",
    "ivf":               "Infertility and assisted reproduction",
    "lasik":             "LASIK",
    "self-inflicted":    "Self-inflicted injuries",
}


def make_decision(claim: Claim, docs: list[ExtractedDocument],
                  policy: Policy, tracer: Tracer) -> Decision:
    """Run the rule pipeline and return a Decision. Always returns something."""

    # 1. Member exists
    member = policy.member(claim.member_id)
    if not member:
        tracer.failed("decision.member", f"Member {claim.member_id} not in roster.")
        return _reject(claim, ["MEMBER_NOT_FOUND"],
                       f"We could not find member {claim.member_id} on this policy. "
                       f"Please verify the member ID.",
                       tracer, confidence=0.95)
    tracer.passed("decision.member",
                  f"Member found: {member['name']} (joined {member.get('join_date', '?')})")

    # 2. Submission deadline
    today = datetime.utcnow().date().isoformat()
    submitted_on = (claim.submitted_at or today)[:10]
    days_since_treatment = days_between(claim.treatment_date, submitted_on)
    deadline = policy.submission_deadline_days()
    if days_since_treatment > deadline:
        msg = (f"This claim was submitted {days_since_treatment} days after the treatment date. "
               f"Claims must be submitted within {deadline} days. We cannot process this claim.")
        tracer.failed("decision.deadline", msg,
                      {"days_since_treatment": days_since_treatment, "deadline": deadline})
        return _reject(claim, ["SUBMISSION_DEADLINE_EXCEEDED"], msg, tracer, confidence=0.95)
    tracer.passed("decision.deadline",
                  f"Submitted within deadline ({days_since_treatment} days ≤ {deadline}).")

    # 3. Minimum amount
    min_amt = policy.minimum_claim_amount()
    if claim.claimed_amount < min_amt:
        msg = (f"The claimed amount ₹{claim.claimed_amount:,.0f} is below the minimum "
               f"claim amount of ₹{min_amt:,.0f}.")
        tracer.failed("decision.minimum_amount", msg)
        return _reject(claim, ["BELOW_MINIMUM"], msg, tracer, confidence=0.95)
    tracer.passed("decision.minimum_amount",
                  f"Claim amount ₹{claim.claimed_amount:,.0f} ≥ ₹{min_amt:,.0f}.")

    # 4. Initial waiting period
    join_date = member.get("join_date")
    if not join_date and member.get("primary_member_id"):
        primary = policy.member(member["primary_member_id"])
        join_date = primary.get("join_date") if primary else None
    days_since_join = None
    if join_date:
        days_since_join = days_between(join_date, claim.treatment_date)
        init_wp = policy.initial_waiting_period_days()
        if days_since_join < init_wp:
            eligibility_date = add_days(join_date, init_wp)
            msg = (f"You are within the initial {init_wp}-day waiting period after joining the policy. "
                   f"Claims become eligible from {eligibility_date}.")
            tracer.failed("decision.waiting_period.initial", msg,
                          {"days_since_join": days_since_join, "required": init_wp,
                           "eligibility_date": eligibility_date})
            return _reject(claim, ["WAITING_PERIOD"], msg, tracer, confidence=0.92)
        tracer.passed("decision.waiting_period.initial",
                      f"Past initial {init_wp}-day waiting period.")

    # 5. Exclusions, checked before specific waiting periods because exclusions are permanent
    full_text = _collect_text(docs)
    exclusion_hit = None
    for kw, ex_name in EXCLUSION_KEYWORDS.items():
        if kw in full_text:
            exclusion_hit = (kw, ex_name)
            break
    if exclusion_hit:
        kw, ex_name = exclusion_hit
        msg = (f"This claim relates to a treatment that is not covered under your policy. "
               f"\"{ex_name}\" is in the policy exclusions list. "
               f"(Matched on \"{kw}\" in the submitted documents.)")
        tracer.failed("decision.exclusion", msg, {"matched_keyword": kw, "exclusion": ex_name})
        return _reject(claim, ["EXCLUDED_CONDITION"], msg, tracer, confidence=0.92)
    tracer.passed("decision.exclusion", "No policy exclusions matched.")

    # 6. Specific-condition waiting periods
    if join_date and days_since_join is not None:
        diag_text = " ".join(filter(None, [d.diagnosis or "" for d in docs])).lower()
        # Tokenise for word-boundary matching so "hernia" doesn't match "herniation"
        import re
        diag_tokens = set(re.findall(r"[a-z0-9]+", diag_text))
        for cond, days_required in policy.specific_waiting_periods_all().items():
            keywords = WAITING_PERIOD_KEYWORDS.get(cond, [cond.replace("_", " ")])
            matched = False
            for k in keywords:
                # Multi-word keywords: substring match; single-word: token match
                if " " in k:
                    if k in diag_text:
                        matched = True
                        break
                else:
                    if k in diag_tokens:
                        matched = True
                        break
            if matched:
                if days_since_join < days_required:
                    eligibility_date = add_days(join_date, days_required)
                    cond_label = cond.replace('_', ' ')
                    msg = (f"Treatment for {cond_label} is subject to a "
                           f"{days_required}-day waiting period from your join date. "
                           f"You will be eligible for {cond_label}-related claims "
                           f"from {eligibility_date}.")
                    tracer.failed(f"decision.waiting_period.{cond}", msg,
                                  {"days_since_join": days_since_join,
                                   "required": days_required,
                                   "eligibility_date": eligibility_date,
                                   "matched_condition": cond})
                    return _reject(claim, ["WAITING_PERIOD"], msg, tracer, confidence=0.92)
                tracer.passed(f"decision.waiting_period.{cond}",
                              f"Past {cond} waiting period ({days_required} days).")

    # 7. Pre-authorisation
    pre_auth_msg = _check_pre_auth(claim, docs, policy)
    if pre_auth_msg:
        tracer.failed("decision.pre_auth", pre_auth_msg)
        return _reject(claim, ["PRE_AUTH_MISSING"], pre_auth_msg, tracer, confidence=0.92)
    tracer.passed("decision.pre_auth", "Pre-authorisation not required or satisfied.")

    # 8. Per-claim limit (CONSULTATION only; see assumptions in the file docstring)
    if claim.claim_category.upper() == "CONSULTATION":
        per_claim = policy.per_claim_limit()
        if per_claim > 0 and claim.claimed_amount > per_claim:
            msg = (f"The claimed amount ₹{claim.claimed_amount:,.0f} exceeds the per-claim "
                   f"limit of ₹{per_claim:,.0f} for {claim.claim_category.lower()} claims.")
            tracer.failed("decision.per_claim_limit", msg,
                          {"claimed": claim.claimed_amount, "limit": per_claim})
            return _reject(claim, ["PER_CLAIM_EXCEEDED"], msg, tracer, confidence=0.95)
        tracer.passed("decision.per_claim_limit",
                      f"₹{claim.claimed_amount:,.0f} ≤ ₹{per_claim:,.0f} per-claim limit.")

    # 9. Line-item adjudication (currently dental only)
    line_decisions: list[LineItemDecision] = []
    approved_amount = 0.0
    any_rejected_items = False
    any_approved_items = False
    if claim.claim_category.upper() == "DENTAL":
        excluded_procedures = [p.lower() for p in policy.dental_excluded_procedures()]
        for d in docs:
            for li in d.line_items or []:
                desc = (li.get("description") or "").lower()
                amount = float(li.get("amount") or 0)
                if any(ex in desc for ex in excluded_procedures):
                    line_decisions.append(LineItemDecision(
                        description=li.get("description") or "",
                        claimed_amount=amount, approved_amount=0.0,
                        status="REJECTED",
                        reason="Cosmetic / excluded dental procedure",
                    ))
                    any_rejected_items = True
                else:
                    line_decisions.append(LineItemDecision(
                        description=li.get("description") or "",
                        claimed_amount=amount, approved_amount=amount,
                        status="APPROVED",
                    ))
                    approved_amount += amount
                    any_approved_items = True
        tracer.info("decision.line_items",
                    f"Dental adjudication: ₹{approved_amount:,.0f} approved across "
                    f"{sum(1 for x in line_decisions if x.status=='APPROVED')} item(s); "
                    f"{sum(1 for x in line_decisions if x.status=='REJECTED')} rejected.",
                    {"line_decisions": [li.__dict__ for li in line_decisions]})
    else:
        approved_amount = float(claim.claimed_amount)
        any_approved_items = True

    if any_rejected_items and not any_approved_items:
        msg = "All line items on this claim were excluded by the policy."
        tracer.failed("decision.line_items", msg)
        return _reject(claim, ["EXCLUDED_CONDITION"], msg, tracer,
                       confidence=0.90, line_items=line_decisions)

    # 10. Fraud signals
    fraud_signals = _check_fraud(claim, policy)
    auto_mr_threshold = float(policy.fraud_thresholds().get("auto_manual_review_above", 0))
    if auto_mr_threshold and claim.claimed_amount > auto_mr_threshold:
        fraud_signals.append(f"HIGH_VALUE_CLAIM (>₹{auto_mr_threshold:,.0f})")
    if fraud_signals:
        tracer.warn("decision.fraud",
                    f"Fraud signals flagged: {', '.join(fraud_signals)}",
                    {"signals": fraud_signals})

    # 11. Financial calculation: network discount → co-pay (in that order)
    rules = policy.category_rules(claim.claim_category)
    network_discount_pct = float(rules.get("network_discount_percent", 0))
    copay_pct = float(rules.get("copay_percent", 0))

    breakdown: list[str] = []
    running = approved_amount
    breakdown.append(f"Starting amount: ₹{running:,.2f}")

    is_network = policy.is_network_hospital(claim.hospital_name) or \
                 any(policy.is_network_hospital(d.hospital_name) for d in docs)

    if is_network and network_discount_pct > 0:
        discount = round(running * (network_discount_pct / 100.0), 2)
        running = round(running - discount, 2)
        breakdown.append(f"Network discount {network_discount_pct:.0f}% on ₹{(running + discount):,.2f} "
                         f"= −₹{discount:,.2f} → ₹{running:,.2f}")
        tracer.info("decision.calc.network_discount",
                    f"Applied {network_discount_pct:.0f}% network discount: −₹{discount:,.2f}")
    else:
        breakdown.append("Network discount: not applicable")

    if copay_pct > 0:
        copay = round(running * (copay_pct / 100.0), 2)
        running = round(running - copay, 2)
        breakdown.append(f"Co-pay {copay_pct:.0f}% on ₹{(running + copay):,.2f} "
                         f"= −₹{copay:,.2f} → ₹{running:,.2f}")
        tracer.info("decision.calc.copay",
                    f"Applied {copay_pct:.0f}% co-pay: −₹{copay:,.2f}")
    else:
        breakdown.append("Co-pay: 0%")

    # Sub-limit: log informationally; not enforced as a hard cap (see file docstring).
    sub_limit = float(rules.get("sub_limit", 0))
    if sub_limit > 0:
        if running > sub_limit:
            tracer.info("decision.calc.sub_limit",
                        f"Note: approved ₹{running:,.2f} is above the category soft sub-limit "
                        f"of ₹{sub_limit:,.0f}; informational only, not enforced.")
        breakdown.append(f"Category sub-limit ₹{sub_limit:,.0f}: informational only.")

    final_approved = round(running, 2)
    breakdown.append(f"FINAL APPROVED: ₹{final_approved:,.2f}")
    tracer.passed("decision.calc.final", f"Final approved amount: ₹{final_approved:,.2f}",
                  {"breakdown": breakdown})

    # Status + manual-review routing
    if fraud_signals:
        status = DecisionStatus.MANUAL_REVIEW.value
    elif any_rejected_items:
        status = DecisionStatus.PARTIAL.value
    else:
        status = DecisionStatus.APPROVED.value

    confidence = max(0.5, 1.0 - tracer.confidence_penalty)
    if status == DecisionStatus.APPROVED.value:
        # Floor: a fully clean approval shouldn't drop below 0.85
        confidence = max(confidence, 0.85)

    user_msg = _success_message(status, final_approved, claim, fraud_signals)

    return Decision(
        claim_id=claim.claim_id,
        status=status,
        approved_amount=final_approved,
        claimed_amount=claim.claimed_amount,
        reasons=fraud_signals if fraud_signals else (
            ["PARTIAL_APPROVAL"] if status == "PARTIAL" else ["COVERED"]
        ),
        user_message=user_msg,
        line_items=line_decisions,
        calculation_breakdown=breakdown,
        confidence_score=round(confidence, 3),
        fraud_signals=fraud_signals,
        trace_id=tracer.trace_id,
    )


# ---- Sub-helpers ----

def _check_pre_auth(claim: Claim, docs: list[ExtractedDocument], policy: Policy) -> str | None:
    """Returns a user-facing message if pre-auth is required and missing, else None."""
    if claim.claim_category.upper() != "DIAGNOSTIC":
        return None
    high_value_tests = policy.high_value_pre_auth_tests()
    threshold = policy.pre_auth_threshold()
    if claim.claimed_amount <= threshold:
        return None
    for d in docs:
        names = [(li.get("description") or "").lower() for li in (d.line_items or [])]
        names.extend([(t or "").lower() for t in (d.tests_ordered or [])])
        if d.diagnosis:
            names.append(d.diagnosis.lower())
        for n in names:
            for hv in high_value_tests:
                if hv.lower() in n:
                    return (f"This claim is for a {hv} above ₹{threshold:,.0f}, which requires "
                            f"pre-authorisation from the insurer. No pre-authorisation document "
                            f"was uploaded. To resubmit: obtain pre-authorisation from ICICI "
                            f"Lombard via the Plum portal before the procedure, then upload the "
                            f"approval letter along with this claim.")
    return None


def _check_fraud(claim: Claim, policy: Policy) -> list[str]:
    """Returns list of fraud signal strings fired."""
    signals = []
    thresholds = policy.fraud_thresholds()

    same_day_limit = int(thresholds.get("same_day_claims_limit", 0))
    if same_day_limit > 0 and claim.claims_history:
        same_day_count = sum(1 for c in claim.claims_history
                             if c.get("date") == claim.treatment_date)
        total_today = same_day_count + 1
        if total_today > same_day_limit:
            signals.append(f"SAME_DAY_CLAIM_LIMIT_EXCEEDED "
                           f"({total_today} claims today, limit {same_day_limit})")

    monthly_limit = int(thresholds.get("monthly_claims_limit", 0))
    if monthly_limit > 0 and claim.claims_history:
        month_prefix = claim.treatment_date[:7]
        monthly_count = sum(1 for c in claim.claims_history
                            if (c.get("date") or "")[:7] == month_prefix)
        if monthly_count + 1 > monthly_limit:
            signals.append(f"MONTHLY_CLAIM_LIMIT_EXCEEDED "
                           f"({monthly_count + 1} claims this month, limit {monthly_limit})")

    return signals


def _reject(claim: Claim, reason_codes: list[str], user_message: str,
            tracer: Tracer, confidence: float = 0.9,
            line_items: list[LineItemDecision] | None = None) -> Decision:
    final_conf = round(max(0.5, confidence - tracer.confidence_penalty), 3)
    return Decision(
        claim_id=claim.claim_id,
        status=DecisionStatus.REJECTED.value,
        approved_amount=0.0,
        claimed_amount=claim.claimed_amount,
        reasons=reason_codes,
        user_message=user_message,
        line_items=line_items or [],
        confidence_score=final_conf,
        trace_id=tracer.trace_id,
    )


def _success_message(status: str, approved_amount: float, claim: Claim,
                     fraud_signals: list[str]) -> str:
    if status == "MANUAL_REVIEW":
        return (f"This claim has been flagged for manual review due to unusual patterns: "
                f"{', '.join(fraud_signals)}. A claims specialist will review it within "
                f"2 business days.")
    if status == "PARTIAL":
        return (f"Your claim was partially approved for ₹{approved_amount:,.2f} of the "
                f"₹{claim.claimed_amount:,.2f} claimed. Some line items were not covered; "
                f"see the line-item breakdown for details.")
    return f"Your claim has been approved for ₹{approved_amount:,.2f}."
