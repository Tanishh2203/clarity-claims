# Evaluation Report

**Result: 12/12 test cases passed.**

Each section shows the test case, the system's decision, the trace, and whether it matched the expected outcome.

## TC001 — Wrong Document Uploaded

**Result: ✅ PASS**

### Decision

- **Status:** NEEDS_RESUBMISSION
- **Approved amount:** ₹0.00
- **Claimed amount:** ₹1,500.00
- **Confidence:** 0.95
- **Reasons:** DOCUMENT_VERIFICATION_FAILED

**User message:** For a consultation claim we need: prescription, hospital bill. You uploaded 2 prescriptions, which is missing a hospital bill. Please upload a hospital bill and resubmit.

### Trace
```
· [orchestrator] Starting claim CLM_3029a295 for member EMP001
· [verifier] Claim category CONSULTATION requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'PRESCRIPTION']
✗ [verifier.required_docs] For a consultation claim we need: prescription, hospital bill. You uploaded 2 prescriptions, which is missing a hospital bill. Please upload a hospital bill and resubmit.
```

### Expected (from test_cases.json)
```json
{
  "decision": null,
  "system_must": [
    "Stop before making any claim decision",
    "Tell the member specifically what document type was uploaded and what is needed instead",
    "Not return a generic error \u2014 the message must name the uploaded document type and the required document type"
  ]
}
```

---

## TC002 — Unreadable Document

**Result: ✅ PASS**

### Decision

- **Status:** NEEDS_RESUBMISSION
- **Approved amount:** ₹0.00
- **Claimed amount:** ₹800.00
- **Confidence:** 0.95
- **Reasons:** DOCUMENT_VERIFICATION_FAILED

**User message:** We could not read the pharmacy bill (blurry_bill.jpg). Please re-upload this document as a clearer photo or scan. Make sure the text is in focus and not cut off. Your other documents are fine and do not need to be re-uploaded.

### Trace
```
· [orchestrator] Starting claim CLM_c23b2ad4 for member EMP004
· [verifier] Claim category PHARMACY requires ['PRESCRIPTION', 'PHARMACY_BILL']; uploaded ['PRESCRIPTION', 'PHARMACY_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'PHARMACY_BILL']
✗ [verifier.readability] We could not read the pharmacy bill (blurry_bill.jpg). Please re-upload this document as a clearer photo or scan. Make sure the text is in focus and not cut off. Your other documents are fine and do not need to be re-uploaded.
```

### Expected (from test_cases.json)
```json
{
  "decision": null,
  "system_must": [
    "Identify that the pharmacy bill cannot be read",
    "Ask the member to re-upload that specific document",
    "Not reject the claim outright"
  ]
}
```

---

## TC003 — Documents Belong to Different Patients

**Result: ✅ PASS**

### Decision

- **Status:** NEEDS_RESUBMISSION
- **Approved amount:** ₹0.00
- **Claimed amount:** ₹1,500.00
- **Confidence:** 0.95
- **Reasons:** DOCUMENT_VERIFICATION_FAILED

**User message:** The documents you uploaded appear to belong to different patients: Rajesh Kumar on F005; Arjun Mehta on F006. All documents for a single claim must be for the same patient. Please re-check and upload the correct documents.

### Trace
```
· [orchestrator] Starting claim CLM_16b627a4 for member EMP001
· [verifier] Claim category CONSULTATION requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
✗ [verifier.patient_consistency] The documents you uploaded appear to belong to different patients: Rajesh Kumar on F005; Arjun Mehta on F006. All documents for a single claim must be for the same patient. Please re-check and upload the correct documents.
```

### Expected (from test_cases.json)
```json
{
  "decision": null,
  "system_must": [
    "Detect that the documents belong to different people",
    "Surface this to the member with the specific names found on each document",
    "Not proceed to a claim decision"
  ]
}
```

---

## TC004 — Clean Consultation — Full Approval

**Result: ✅ PASS**

### Decision

- **Status:** APPROVED
- **Approved amount:** ₹1,350.00
- **Claimed amount:** ₹1,500.00
- **Confidence:** 1.0
- **Reasons:** COVERED

**User message:** Your claim has been approved for ₹1,350.00.

### Calculation
```
Starting amount: ₹1,500.00
Network discount: not applicable
Co-pay 10% on ₹1,500.00 = −₹150.00 → ₹1,350.00
Category sub-limit ₹2,000: informational only.
FINAL APPROVED: ₹1,350.00
```

### Trace
```
· [orchestrator] Starting claim CLM_d32954e0 for member EMP001
· [verifier] Claim category CONSULTATION requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
✓ [verifier.patient_consistency] All documents are for the same patient: Rajesh Kumar
✓ [extractor.offline] Used provided content for F007 (type=PRESCRIPTION)
✓ [extractor.offline] Used provided content for F008 (type=HOSPITAL_BILL)
✓ [decision.member] Member found: Rajesh Kumar (joined 2024-04-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹1,500 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✓ [decision.exclusion] No policy exclusions matched.
✓ [decision.pre_auth] Pre-authorisation not required or satisfied.
✓ [decision.per_claim_limit] ₹1,500 ≤ ₹5,000 per-claim limit.
· [decision.calc.copay] Applied 10% co-pay: −₹150.00
✓ [decision.calc.final] Final approved amount: ₹1,350.00
```

### Expected (from test_cases.json)
```json
{
  "decision": "APPROVED",
  "approved_amount": 1350,
  "notes": "10% co-pay applied on consultation category (\u20b9150 deducted)",
  "confidence_score": "above 0.85"
}
```

---

## TC005 — Waiting Period — Diabetes

**Result: ✅ PASS**

### Decision

- **Status:** REJECTED
- **Approved amount:** ₹0.00
- **Claimed amount:** ₹3,000.00
- **Confidence:** 0.92
- **Reasons:** WAITING_PERIOD

**User message:** Treatment for diabetes is subject to a 90-day waiting period from your join date. You will be eligible for diabetes-related claims from 2024-11-30.

### Trace
```
· [orchestrator] Starting claim CLM_5f893217 for member EMP005
· [verifier] Claim category CONSULTATION requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
✓ [verifier.patient_consistency] All documents are for the same patient: Vikram Joshi
✓ [extractor.offline] Used provided content for F009 (type=PRESCRIPTION)
✓ [extractor.offline] Used provided content for F010 (type=HOSPITAL_BILL)
✓ [decision.member] Member found: Vikram Joshi (joined 2024-09-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹3,000 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✓ [decision.exclusion] No policy exclusions matched.
✗ [decision.waiting_period.diabetes] Treatment for diabetes is subject to a 90-day waiting period from your join date. You will be eligible for diabetes-related claims from 2024-11-30.
```

### Expected (from test_cases.json)
```json
{
  "decision": "REJECTED",
  "rejection_reasons": [
    "WAITING_PERIOD"
  ],
  "system_must": [
    "State the date from which the member will be eligible for diabetes-related claims"
  ]
}
```

---

## TC006 — Dental Partial Approval — Cosmetic Exclusion

**Result: ✅ PASS**

### Decision

- **Status:** PARTIAL
- **Approved amount:** ₹8,000.00
- **Claimed amount:** ₹12,000.00
- **Confidence:** 1.0
- **Reasons:** PARTIAL_APPROVAL

**User message:** Your claim was partially approved for ₹8,000.00 of the ₹12,000.00 claimed. Some line items were not covered; see the line-item breakdown for details.

### Line items

| Description | Claimed | Approved | Status | Reason |
|-------------|--------:|---------:|--------|--------|
| Root Canal Treatment | ₹8,000 | ₹8,000 | APPROVED | — |
| Teeth Whitening | ₹4,000 | ₹0 | REJECTED | Cosmetic / excluded dental procedure |

### Calculation
```
Starting amount: ₹8,000.00
Network discount: not applicable
Co-pay: 0%
Category sub-limit ₹10,000: informational only.
FINAL APPROVED: ₹8,000.00
```

### Trace
```
· [orchestrator] Starting claim CLM_b753cec6 for member EMP002
· [verifier] Claim category DENTAL requires ['HOSPITAL_BILL']; uploaded ['HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
✓ [verifier.patient_consistency] All documents are for the same patient: Priya Singh
✓ [extractor.offline] Used provided content for F011 (type=HOSPITAL_BILL)
✓ [decision.member] Member found: Priya Singh (joined 2024-04-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹12,000 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✓ [decision.exclusion] No policy exclusions matched.
✓ [decision.pre_auth] Pre-authorisation not required or satisfied.
· [decision.line_items] Dental adjudication: ₹8,000 approved across 1 item(s); 1 rejected.
✓ [decision.calc.final] Final approved amount: ₹8,000.00
```

### Expected (from test_cases.json)
```json
{
  "decision": "PARTIAL",
  "approved_amount": 8000,
  "system_must": [
    "Itemize which line items were approved and which were rejected",
    "State the reason for each rejection at the line-item level"
  ]
}
```

---

## TC007 — MRI Without Pre-Authorization

**Result: ✅ PASS**

### Decision

- **Status:** REJECTED
- **Approved amount:** ₹0.00
- **Claimed amount:** ₹15,000.00
- **Confidence:** 0.92
- **Reasons:** PRE_AUTH_MISSING

**User message:** This claim is for a MRI above ₹10,000, which requires pre-authorisation from the insurer. No pre-authorisation document was uploaded. To resubmit: obtain pre-authorisation from ICICI Lombard via the Plum portal before the procedure, then upload the approval letter along with this claim.

### Trace
```
· [orchestrator] Starting claim CLM_ab493dd1 for member EMP007
· [verifier] Claim category DIAGNOSTIC requires ['PRESCRIPTION', 'LAB_REPORT', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'LAB_REPORT', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'LAB_REPORT', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
· [verifier.patient_consistency] No patient name on any document; consistency check skipped.
✓ [extractor.offline] Used provided content for F012 (type=PRESCRIPTION)
✓ [extractor.offline] Used provided content for F013 (type=LAB_REPORT)
✓ [extractor.offline] Used provided content for F014 (type=HOSPITAL_BILL)
✓ [decision.member] Member found: Suresh Patil (joined 2024-04-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹15,000 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✓ [decision.exclusion] No policy exclusions matched.
✗ [decision.pre_auth] This claim is for a MRI above ₹10,000, which requires pre-authorisation from the insurer. No pre-authorisation document was uploaded. To resubmit: obtain pre-authorisation from ICICI Lombard via the Plum portal before the procedure, then upload the approval letter along with this claim.
```

### Expected (from test_cases.json)
```json
{
  "decision": "REJECTED",
  "rejection_reasons": [
    "PRE_AUTH_MISSING"
  ],
  "system_must": [
    "Explain that pre-authorization was required and not obtained",
    "Tell the member what they should do to resubmit with pre-auth"
  ]
}
```

---

## TC008 — Per-Claim Limit Exceeded

**Result: ✅ PASS**

### Decision

- **Status:** REJECTED
- **Approved amount:** ₹0.00
- **Claimed amount:** ₹7,500.00
- **Confidence:** 0.95
- **Reasons:** PER_CLAIM_EXCEEDED

**User message:** The claimed amount ₹7,500 exceeds the per-claim limit of ₹5,000 for consultation claims.

### Trace
```
· [orchestrator] Starting claim CLM_0c601ec0 for member EMP003
· [verifier] Claim category CONSULTATION requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
· [verifier.patient_consistency] No patient name on any document; consistency check skipped.
✓ [extractor.offline] Used provided content for F015 (type=PRESCRIPTION)
✓ [extractor.offline] Used provided content for F016 (type=HOSPITAL_BILL)
✓ [decision.member] Member found: Amit Verma (joined 2024-04-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹7,500 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✓ [decision.exclusion] No policy exclusions matched.
✓ [decision.pre_auth] Pre-authorisation not required or satisfied.
✗ [decision.per_claim_limit] The claimed amount ₹7,500 exceeds the per-claim limit of ₹5,000 for consultation claims.
```

### Expected (from test_cases.json)
```json
{
  "decision": "REJECTED",
  "rejection_reasons": [
    "PER_CLAIM_EXCEEDED"
  ],
  "system_must": [
    "State the per-claim limit and the claimed amount clearly in the rejection message"
  ]
}
```

---

## TC009 — Fraud Signal — Multiple Same-Day Claims

**Result: ✅ PASS**

### Decision

- **Status:** MANUAL_REVIEW
- **Approved amount:** ₹4,320.00
- **Claimed amount:** ₹4,800.00
- **Confidence:** 0.95
- **Reasons:** SAME_DAY_CLAIM_LIMIT_EXCEEDED (4 claims today, limit 2)
- **Fraud signals:** SAME_DAY_CLAIM_LIMIT_EXCEEDED (4 claims today, limit 2)

**User message:** This claim has been flagged for manual review due to unusual patterns: SAME_DAY_CLAIM_LIMIT_EXCEEDED (4 claims today, limit 2). A claims specialist will review it within 2 business days.

### Calculation
```
Starting amount: ₹4,800.00
Network discount: not applicable
Co-pay 10% on ₹4,800.00 = −₹480.00 → ₹4,320.00
Category sub-limit ₹2,000: informational only.
FINAL APPROVED: ₹4,320.00
```

### Trace
```
· [orchestrator] Starting claim CLM_42d2ec60 for member EMP008
· [verifier] Claim category CONSULTATION requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
· [verifier.patient_consistency] No patient name on any document; consistency check skipped.
✓ [extractor.offline] Used provided content for F017 (type=PRESCRIPTION)
✓ [extractor.offline] Used provided content for F018 (type=HOSPITAL_BILL)
✓ [decision.member] Member found: Ravi Menon (joined 2024-04-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹4,800 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✓ [decision.exclusion] No policy exclusions matched.
✓ [decision.pre_auth] Pre-authorisation not required or satisfied.
✓ [decision.per_claim_limit] ₹4,800 ≤ ₹5,000 per-claim limit.
! [decision.fraud] Fraud signals flagged: SAME_DAY_CLAIM_LIMIT_EXCEEDED (4 claims today, limit 2)
· [decision.calc.copay] Applied 10% co-pay: −₹480.00
· [decision.calc.sub_limit] Note: approved ₹4,320.00 is above the category soft sub-limit of ₹2,000; informational only, not enforced.
✓ [decision.calc.final] Final approved amount: ₹4,320.00
```

### Expected (from test_cases.json)
```json
{
  "decision": "MANUAL_REVIEW",
  "system_must": [
    "Flag the unusual same-day claim pattern",
    "Route to manual review rather than auto-rejecting",
    "Include the specific signals that triggered the flag in the output"
  ]
}
```

---

## TC010 — Network Hospital — Discount Applied

**Result: ✅ PASS**

### Decision

- **Status:** APPROVED
- **Approved amount:** ₹3,240.00
- **Claimed amount:** ₹4,500.00
- **Confidence:** 1.0
- **Reasons:** COVERED

**User message:** Your claim has been approved for ₹3,240.00.

### Calculation
```
Starting amount: ₹4,500.00
Network discount 20% on ₹4,500.00 = −₹900.00 → ₹3,600.00
Co-pay 10% on ₹3,600.00 = −₹360.00 → ₹3,240.00
Category sub-limit ₹2,000: informational only.
FINAL APPROVED: ₹3,240.00
```

### Trace
```
· [orchestrator] Starting claim CLM_e9ff1c36 for member EMP010
· [verifier] Claim category CONSULTATION requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
✓ [verifier.patient_consistency] All documents are for the same patient: Deepak Shah
✓ [extractor.offline] Used provided content for F019 (type=PRESCRIPTION)
✓ [extractor.offline] Used provided content for F020 (type=HOSPITAL_BILL)
✓ [decision.member] Member found: Deepak Shah (joined 2024-04-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹4,500 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✓ [decision.exclusion] No policy exclusions matched.
✓ [decision.pre_auth] Pre-authorisation not required or satisfied.
✓ [decision.per_claim_limit] ₹4,500 ≤ ₹5,000 per-claim limit.
· [decision.calc.network_discount] Applied 20% network discount: −₹900.00
· [decision.calc.copay] Applied 10% co-pay: −₹360.00
· [decision.calc.sub_limit] Note: approved ₹3,240.00 is above the category soft sub-limit of ₹2,000; informational only, not enforced.
✓ [decision.calc.final] Final approved amount: ₹3,240.00
```

### Expected (from test_cases.json)
```json
{
  "decision": "APPROVED",
  "approved_amount": 3240,
  "notes": "Network discount (20%) applied first on \u20b94,500 = \u20b93,600. Co-pay (10%) applied on \u20b93,600 = \u20b9360 deducted. Final: \u20b93,240.",
  "system_must": [
    "Apply network discount before co-pay, not after",
    "Show the breakdown of discount and co-pay in the decision output"
  ]
}
```

---

## TC011 — Component Failure — Graceful Degradation

**Result: ✅ PASS**

### Decision

- **Status:** APPROVED
- **Approved amount:** ₹4,000.00
- **Claimed amount:** ₹4,000.00
- **Confidence:** 0.7
- **Reasons:** COVERED
- **Fraud signals:** DEGRADED_PROCESSING
- **Degraded run:** yes

**User message:** Your claim has been approved for ₹4,000.00. Note: part of the automated processing was incomplete; this decision will be confirmed by a claims specialist.

### Calculation
```
Starting amount: ₹4,000.00
Network discount: not applicable
Co-pay: 0%
Category sub-limit ₹8,000: informational only.
FINAL APPROVED: ₹4,000.00
```

### Trace
```
· [orchestrator] Starting claim CLM_d1d2bf9a for member EMP006
· [verifier] Claim category ALTERNATIVE_MEDICINE requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
· [verifier.patient_consistency] No patient name on any document; consistency check skipped.
· [orchestrator.failure_sim] simulate_component_failure flag set — injecting Extractor failure.
X [orchestrator.extractor] Extractor failed: Simulated extractor failure. Falling back to provided document content where available.
✓ [decision.member] Member found: Kavita Nair (joined 2024-04-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹4,000 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✓ [decision.exclusion] No policy exclusions matched.
✓ [decision.pre_auth] Pre-authorisation not required or satisfied.
✓ [decision.calc.final] Final approved amount: ₹4,000.00
```

### Expected (from test_cases.json)
```json
{
  "decision": "APPROVED",
  "system_must": [
    "Not crash or return a 500 error",
    "Indicate in the output that a component failed and was skipped",
    "Return a confidence score lower than a normal full-pipeline approval",
    "Include a note that manual review is recommended due to incomplete processing"
  ]
}
```

---

## TC012 — Excluded Treatment

**Result: ✅ PASS**

### Decision

- **Status:** REJECTED
- **Approved amount:** ₹0.00
- **Claimed amount:** ₹8,000.00
- **Confidence:** 0.92
- **Reasons:** EXCLUDED_CONDITION

**User message:** This claim relates to a treatment that is not covered under your policy. "Obesity and weight loss programs" is in the policy exclusions list. (Matched on "obesity" in the submitted documents.)

### Trace
```
· [orchestrator] Starting claim CLM_beb9b6e5 for member EMP009
· [verifier] Claim category CONSULTATION requires ['PRESCRIPTION', 'HOSPITAL_BILL']; uploaded ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.required_docs] All required document types present: ['PRESCRIPTION', 'HOSPITAL_BILL']
✓ [verifier.readability] All documents readable.
· [verifier.patient_consistency] No patient name on any document; consistency check skipped.
✓ [extractor.offline] Used provided content for F023 (type=PRESCRIPTION)
✓ [extractor.offline] Used provided content for F024 (type=HOSPITAL_BILL)
✓ [decision.member] Member found: Anita Desai (joined 2024-04-01)
✓ [decision.deadline] Submitted within deadline (0 days ≤ 30).
✓ [decision.minimum_amount] Claim amount ₹8,000 ≥ ₹500.
✓ [decision.waiting_period.initial] Past initial 30-day waiting period.
✗ [decision.exclusion] This claim relates to a treatment that is not covered under your policy. "Obesity and weight loss programs" is in the policy exclusions list. (Matched on "obesity" in the submitted documents.)
```

### Expected (from test_cases.json)
```json
{
  "decision": "REJECTED",
  "rejection_reasons": [
    "EXCLUDED_CONDITION"
  ],
  "confidence_score": "above 0.90"
}
```

---
