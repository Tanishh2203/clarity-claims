# Architecture

## What this is

A pipeline that processes one health insurance claim end to end. Inputs: a claim
submission with documents. Outputs: a Decision (APPROVED / PARTIAL / REJECTED /
MANUAL_REVIEW / NEEDS_RESUBMISSION) with a full audit trail of every check that
was run.

Four stages, run by `orchestrator.run_pipeline`:

```
   claim
     |
     v
  [intake]  ---failure---> NEEDS_RESUBMISSION
     |
     v
  [verifier] -fails-> NEEDS_RESUBMISSION (with a specific re-upload message)
     |
     v
  [extractor]
     |
     v
  [decision]
     |
     v
  Decision + Trace
```

Every component writes structured events to a Tracer. The final list of trace
events is the audit log; it's what a non-engineer (compliance, ops, a regulator)
can read to understand exactly why a claim was decided the way it was.

## The core design choice

LLM for reading documents. Plain Python for the actual decision.

The shortest path to a working prototype is one big LLM agent: hand it the docs
and the policy text, ask it to decide. It would handle the easy cases. But
insurance has constraints that push back hard:

* A regulator (or an angry member) can ask "why was this rejected" and the
  answer has to be reproducible. "The model said so" doesn't hold up.
* The 12 test cases pin down exact rupee amounts. TC010 expects 3240, not
  3239 and not 3241. Getting an LLM to reliably hit exact arithmetic across
  thousands of claims is a losing battle.
* The same claim must always produce the same decision. LLMs don't promise that.

So extraction (reading messy Indian medical documents with mixed handwriting and
formats) uses Claude with vision, because that's where AI is actually better
than the alternatives. Everything from `decision.py` onwards is pure-Python
rules. Both halves push into the same Tracer so the audit story is end to end.


## File layout

```
models.py        dataclass contracts (Claim, Decision, etc.)
policy.py        typed access to policy_terms.json
trace.py         structured event collector
verifier.py      document gate (TC001-003)
extractor.py     offline + LLM extraction paths
llm.py           Claude vision client; optional
decision.py      the rules engine
orchestrator.py  pipeline + error handling
eval_runner.py   runs all 12 test cases, writes EVAL_REPORT.md
app.py           Streamlit UI
tests/           unit tests
```

## The check order in `decision.py`

Eleven checks, in this order:

1. Member exists in the roster
2. Submission within 30 days of treatment
3. Claim amount at least the minimum (500)
4. Initial waiting period from join date passed
5. Exclusions
6. Specific waiting periods
7. Pre-authorization for high-value diagnostics
8. Per-claim limit (consultations only; see assumptions)
9. Line-item adjudication (dental cosmetic procedures filtered out)
10. Fraud signals
11. Financial calculation: network discount, then co-pay

Order matters in two places.

Exclusions are checked before specific waiting periods. TC012 has a morbid
obesity / bariatric claim. "Obesity and weight loss programs" is in the
exclusions list. The `obesity_treatment` specific waiting period is also 365
days. If you check the waiting period first, the system would tell the member
they'll be eligible in 165 days. That's a lie. Exclusions are permanent;
waiting won't make an excluded condition covered. So exclusions go first.

In the financial calculation, the network discount is applied before the
co-pay. TC010: 4500 at Apollo, with a 20% network discount and a 10% co-pay.
Discount first: 4500 * 0.8 = 3600. Then co-pay: 3600 * 0.9 = 3240. The
discount reflects the hospital's negotiated rate with the insurer. The co-pay
is the member's share of what remains after that negotiation. So discount,
then co-pay.

## Assumptions

A few places where the policy text and the test cases didn't reconcile cleanly.
I noted my interpretation in each case. In a real engagement these would go
back to the policy owner for clarification.

**`per_claim_limit` of 5000 applies only to consultation claims.** The policy
text writes this as a global limit. But TC006 approves a dental claim of 8000,
and TC008 rejects a consultation claim of 7500 for exactly this reason. The
only reading consistent with both is "consultation only".

**Category `sub_limit` is logged but not enforced as a cap.** TC010 expects
3240 approved on a consultation, but the consultation `sub_limit` is 2000. If
sub_limit were a hard cap, TC010 would fail. So I treat sub_limit as
informational. Possibly the policy author intended it as a per-line-item limit
(e.g. the consultation fee component capped at 2000) rather than the total. To
be confirmed with the business.

**Word boundaries on diagnosis keyword matching.** TC007 has the diagnosis
"Suspected Lumbar Disc Herniation". A naive substring match on "hernia" would
trigger the hernia waiting period (365 days), which would be wrong. So
single-word waiting-period keywords match whole tokens. Multi-word keywords
keep substring matching (those are unambiguous).

**Exclusion check is a curated keyword dictionary.** This is the weakest part
of the system. "Diet plan" in `EXCLUSION_KEYWORDS` would match "diet plan for
recovery from a covered condition" wrongly. The right answer in production is
a clinical ontology (SNOMED-CT) where diagnoses carry codes and exclusions are
sets of codes. For the timeline of this assignment the dictionary is the right
shortcut, but it's the first thing I'd replace.

**Test cases treated as same-day submissions.** The provided fixtures are dated
late 2024. Running them today fails the 30-day submission deadline because
the wall-clock has moved on. The eval runner explicitly sets `submitted_at =
treatment_date` for fixtures. Production submissions use the real timestamp.

## Decision statuses

Four real decision statuses: APPROVED, PARTIAL, REJECTED, MANUAL_REVIEW. A
fifth status, NEEDS_RESUBMISSION, marks the case where the document verifier
short-circuits the pipeline before a real decision can be made (TC001, TC002,
TC003). This matches what the provided test cases expect ("decision: null"
for the early-stop cases). It's not a replacement for the four real
decisions; it's the marker for "no decision yet, please fix the documents
and resubmit". A claim that reaches the decision engine always returns one
of the four real statuses.

## Graceful failure

TC011 exists specifically to test this. With `simulate_component_failure=true`,
the orchestrator forces a crash in the extractor. The pipeline catches it,
falls back to whatever document content is available (which the test case
provides as `content`), runs the decision engine on that, and produces a
result. The result is marked `degraded=True`, confidence is capped at 0.70,
and `DEGRADED_PROCESSING` is added to the fraud signals. The user-facing
message includes a note that a claims specialist will verify the decision.

Every stage in `orchestrator.run_pipeline` is wrapped in try/except. Even a
crash in the decision engine itself returns a MANUAL_REVIEW response rather
than a 500 to the caller.

## Confidence

Confidence is built from the trace, not invented at the end. Each warning or
error logged into the tracer carries a `confidence_impact` (e.g. 0.05 for
missing patient names, 0.10 for an extractor fallback, 0.25 for a hard
component failure). Final confidence is `1.0 - sum(impacts)` with a floor of
0.50. Clean approvals are floored at 0.85; degraded runs are capped at 0.70.

The point: confidence is a function of observable events that happened during
processing. It isn't a number the system makes up.

## What I'd build next

The exclusion keyword dictionary is the first thing to go. Replace with a
clinical ontology.

The pre-auth check today scans line item descriptions for high-value test
names. It should look for an actual pre-authorization approval document
uploaded with the claim, and validate the approval ID against the insurer.

Each line item should carry its own category. A "consultation" claim today
might include pharmacy items; those should be adjudicated against pharmacy
rules rather than lumped under consultation.

Confidence impacts (0.05, 0.10, 0.25) are reasonable guesses. They should be
calibrated from real overturn data over time. Are 0.7-confidence approvals
actually overturned more often in manual review than 0.9 ones? If not, the
constants are wrong.

In production, the rules engine should sit behind a FastAPI service rather
than be imported by a Streamlit app. The same engine then serves the mobile
claim flow, customer support tooling, and audit dashboards from one source
of truth.

## Scaling

The decision engine is a pure function, so horizontal scaling is free. At 10x
volume the real bottlenecks would be:

LLM extraction throughput. Cache extraction results by document content hash
so resubmissions don't re-extract. Use a smaller model for routine document
types (e.g. clean printed pharmacy bills).

Member history lookups for the fraud rules. Same-day / monthly aggregations
need indexed access. In Postgres: index `(member_id, treatment_date)`. In
practice you'd cache rolling windows in Redis with a 24h TTL.

Trace volume. Each claim emits 20-50 events. At 10x volume that's millions
per day. Stream events to a columnar store (Clickhouse / BigQuery) and keep
last 30 days in the hot path for live audit lookups.

## Limitations

Diagnosis matching is English-only. A bill in Hindi or Tamil wouldn't match
the keywords. The extractor's prompt should translate diagnoses to English
before they reach the decision engine.

No document deduplication. The same scanned bill submitted twice gets
processed twice. The same-day-claim fraud rule would catch the duplicate
most of the time, but it's not the right place for that check.

Each claim is decided in isolation. A pattern of small claims across months
that adds up to managing a pre-existing condition wouldn't be detected.
This could become a fraud signal once claims history is wired in.

The pre-auth check is shallow; see "What I'd build next".

## Running it

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 eval_runner.py
```

Expected: `12/12 cases passed.` See README.md for the UI and tests.