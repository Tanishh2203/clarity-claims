# Plum Claims

Implementation of the Plum AI Engineer take-home. Processes health insurance
claims through a 4-stage pipeline: a deterministic decision engine on top of
LLM-based document extraction.

**12 / 12 test cases passing.** Run `python3 eval_runner.py` to verify.

## Quick start

```
python3 -m venv .venv
source .venv/bin/activate           # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Run the eval suite:

```
python3 eval_runner.py
```

Output should end with `12/12 cases passed.` and write a fresh
`EVAL_REPORT.md`.

Run the UI:

```
streamlit run app.py
```

Three tabs: submit a claim, run the eval suite from the browser, view
the architecture doc.

## Running with real document extraction

The eval suite never calls the LLM. It uses pre-extracted content from the
test fixtures. To exercise the Claude vision extractor on real document
images or PDFs:

```
export ANTHROPIC_API_KEY=sk-ant-...
streamlit run app.py
```

In the UI, uncheck "Use a quick fixture" and upload images / PDFs. Without
an API key, file uploads fall back to using just the declared document
type (no actual content extraction).

## Tests

```
pytest tests/
```

If pytest isn't installed, use the inline harness in `tests/run_tests.py`:

```
python3 tests/run_tests.py
```

15 unit tests across the decision engine and verifier.

## Reading order

If you're reading this code for the first time:

1. `ARCHITECTURE.md` for the design and the assumptions
2. `decision.py` for the rules engine (the file docstring lists the check order)
3. `orchestrator.py` for how the stages fit together and how failures are handled
4. `eval_runner.py` to see how the 12 test cases are run

## Layout

```
plum_claims/
  ARCHITECTURE.md       design doc
  CONTRACTS.md          interface specs for each component
  EVAL_REPORT.md        auto-generated; written by eval_runner.py
  README.md             this file
  requirements.txt
  policy_terms.json     provided, unchanged
  test_cases.json       provided, unchanged

  models.py             dataclass contracts
  policy.py             typed access to policy_terms.json
  trace.py              structured event collector
  verifier.py           document gate (TC001-003)
  extractor.py          offline + LLM extraction paths
  llm.py                Claude vision client
  decision.py           rules engine
  orchestrator.py       pipeline coordinator
  eval_runner.py        eval harness
  app.py                Streamlit UI

  tests/
    test_decision.py    10 tests covering rule branches in decision.py
    test_verifier.py    5 tests covering document gate behaviour
    run_tests.py        stdlib-only test runner
```

## Troubleshooting

The eval suite fails with submission deadline rejections.
The eval runner sets `submitted_at = treatment_date` for fixtures so historical
test data doesn't trip the 30-day rule. If you changed that, restore it.

Streamlit shows an import error for `_render_decision`.
That helper has to be defined before the `tab_submit` block in `app.py`,
because Streamlit executes top to bottom each render.

The decision says NEEDS_RESUBMISSION when it shouldn't.
Check that you uploaded both required document types for the claim category
(consultation needs prescription + hospital bill) and that the declared types
in the dropdowns match.
