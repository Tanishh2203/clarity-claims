# Component Contracts

Interface specs for each component. The dataclasses themselves live in
`models.py`; this document is the human-readable summary.

## 1. Policy

File: `policy.py`. Wraps `policy_terms.json`.

Construction:
```python
policy = Policy.load("policy_terms.json")
```

Selected methods:

| Method | Input | Output | Errors |
|---|---|---|---|
| `member(member_id)` | str | dict or None | None; returns None for unknown IDs |
| `category_rules(category)` | str | dict | None; returns {} for unknown categories |
| `document_requirements(category)` | str | `{"required": [...], "optional": [...]}` | None |
| `per_claim_limit()` | (none) | float | None |
| `initial_waiting_period_days()` | (none) | int | None |
| `specific_waiting_periods_all()` | (none) | dict[condition_key, days] | None |
| `general_exclusions()` | (none) | list[str] | None |
| `is_network_hospital(name)` | str or None | bool | None; False for None |
| `fraud_thresholds()` | (none) | dict | None |

Read-only. Never mutates underlying JSON. Returns sensible empty defaults for
missing keys.

## 2. Tracer

File: `trace.py`. One tracer per claim run.

Construction:
```python
tracer = Tracer()    # auto-generates trace_id
```

Methods:

| Method | Effect |
|---|---|
| `info(stage, detail, data=None)` | Append an info event |
| `passed(stage, detail, data=None)` | Append a check-pass event |
| `failed(stage, detail, data=None, ci=0.0)` | Append a check-fail event; add ci to confidence_penalty |
| `warn(stage, detail, data=None, ci=0.05)` | Append a warn event; add ci to confidence_penalty |
| `error(stage, detail, data=None, ci=0.20)` | Append an error event; add ci to confidence_penalty |
| `as_list()` | Return events as list of dicts |
| `pretty()` | Return events as a human-readable string |

`confidence_penalty` is monotonically non-decreasing across a run. Events are
in chronological order of emission.

## 3. Document Verifier

File: `verifier.py`.

Signature:
```python
verify_documents(claim, policy, tracer) -> VerifierResult
```

`VerifierResult` has:
- `passed: bool`
- `user_message: str or None`
- `missing_required_types: list[str]`
- `uploaded_types: list[str]`
- `unreadable_files: list[str]`
- `patient_name_mismatches: list[dict]`

Checks run in order; first failure short-circuits:
1. All `document_requirements.required` types present in the upload
2. No document marked `quality == "UNREADABLE"`
3. All documents with a discoverable patient name agree on that name

Never raises. Failures encoded in `passed=False`. When `passed=False`,
`user_message` is set and is specific enough that a member can act on it
without contacting support.

## 4. Extractor

File: `extractor.py`. Calls `llm.py` for the LLM path.

Signatures:
```python
extract_all(claim, tracer) -> list[ExtractedDocument]
extract_one(doc, tracer)   -> ExtractedDocument
```

Three paths tried in order: offline (provided content), LLM (Claude vision),
fallback (declared type only).

Never raises. Internal exceptions are caught, logged to the tracer, and a
low-confidence ExtractedDocument is returned.

## 5. Decision Engine

File: `decision.py`.

Signature:
```python
make_decision(claim, docs, policy, tracer) -> Decision
```

`Decision` has:
- `status`: APPROVED / PARTIAL / REJECTED / MANUAL_REVIEW
- `approved_amount`, `claimed_amount`
- `reasons`: list of short codes
- `user_message`: human-readable
- `line_items`: per-item decisions (dental, etc.)
- `calculation_breakdown`: step-by-step math
- `confidence_score`: between 0.5 and 1.0
- `fraud_signals`
- `trace_id`

Properties:
- Pure function. No I/O. No randomness. Same inputs always produce same outputs.
- Total. Always returns a Decision. Never raises.

Reason codes used:
MEMBER_NOT_FOUND, SUBMISSION_DEADLINE_EXCEEDED, BELOW_MINIMUM, WAITING_PERIOD,
EXCLUDED_CONDITION, PRE_AUTH_MISSING, PER_CLAIM_EXCEEDED, PARTIAL_APPROVAL,
COVERED, plus any SAME_DAY_*, MONTHLY_*, HIGH_VALUE_CLAIM fraud signals.

## 6. Orchestrator

File: `orchestrator.py`.

Signature:
```python
run_pipeline(claim, policy) -> (Decision, Tracer, VerifierResult or None)
```

Decision is always present. Status indicates outcome including
`NEEDS_RESUBMISSION` if the verifier blocked. VerifierResult is None when the
intake guard rejected before verification.

Failure handling per stage:

| Stage | On crash |
|---|---|
| Intake | NEEDS_RESUBMISSION |
| Verifier | NEEDS_RESUBMISSION with a generic message; full error in trace |
| Extractor | Fall back to provided content; degraded=True; confidence capped at 0.70 |
| Decision | MANUAL_REVIEW with confidence 0.50 |

Never raises. Always returns within the defined output type.

## 7. LLM client

File: `llm.py`. Only used when ANTHROPIC_API_KEY is set and `doc.file_path`
points to an existing image or PDF.

Signature:
```python
extract_document_with_claude(doc) -> ExtractedDocument
```

Raises on any failure (file missing, API error, JSON parse failure, schema
mismatch). The caller (`extractor.extract_one`) catches and falls back.

Model: Claude Sonnet 4.6 with vision. System prompt enforces strict JSON
output matching the ExtractedDocument schema.

## Data shapes

Canonical definitions in `models.py`.

`Claim` (input):
```
claim_id, member_id, policy_id, claim_category, treatment_date,
claimed_amount, documents[], hospital_name, ytd_claims_amount,
claims_history[], submitted_at, simulate_component_failure
```

`Decision` (output):
```
claim_id, status, approved_amount, claimed_amount, reasons[],
user_message, line_items[], calculation_breakdown[],
confidence_score, degraded, fraud_signals[], trace_id
```

`TraceEvent`:
```
stage, action, outcome, detail, data, timestamp, confidence_impact
```
