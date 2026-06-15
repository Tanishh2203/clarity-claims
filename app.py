"""
app.py — Streamlit UI.

Two-tab interface:

  Tab 1: Submit a Claim
    - Pick a member from the roster
    - Choose claim category, treatment date, claimed amount, hospital
    - Upload documents (or pick from a list of synthetic test fixtures)
    - Hit "Process claim" — runs the full pipeline and renders the decision + trace

  Tab 2: Run Evaluation Suite
    - One button to run all 12 test cases
    - Renders pass/fail summary + per-case decision + trace + expected outcome

Run with:
    streamlit run app.py
"""

from __future__ import annotations
import json
import os
import tempfile
from dataclasses import asdict

import streamlit as st

from models import claim_from_dict, Claim, SubmittedDocument
from policy import Policy
from orchestrator import run_pipeline
from eval_runner import evaluate_case


st.set_page_config(page_title="Plum Claims — AI Engineer Assignment",
                   page_icon="🏥", layout="wide")
st.title("🏥 Plum Claims Processor")
st.caption("Health Insurance Claims Pipeline — AI Engineer assignment submission")


# ---- Cache the policy ----
@st.cache_resource
def get_policy() -> Policy:
    return Policy.load("policy_terms.json")


@st.cache_resource
def get_test_cases() -> dict:
    with open("test_cases.json", "r", encoding="utf-8") as f:
        return json.load(f)


policy = get_policy()


# ---- Render helper (defined before use because Streamlit runs top-to-bottom) ----
def _render_decision(decision, tracer):
    d = asdict(decision)
    status_color = {
        "APPROVED": "✅", "PARTIAL": "🟡", "REJECTED": "❌",
        "MANUAL_REVIEW": "🔍", "NEEDS_RESUBMISSION": "↩️",
    }
    st.markdown(f"## {status_color.get(d['status'], '•')}  Decision: **{d['status']}**")
    cols = st.columns(4)
    cols[0].metric("Approved", f"₹{d['approved_amount']:,.0f}")
    cols[1].metric("Claimed", f"₹{d['claimed_amount']:,.0f}")
    cols[2].metric("Confidence", f"{d['confidence_score']}")
    cols[3].metric("Degraded?", "Yes" if d.get("degraded") else "No")

    st.info(d["user_message"])

    if d.get("reasons"):
        st.write("**Reasons:**", ", ".join(d["reasons"]))
    if d.get("fraud_signals"):
        st.warning("**Fraud signals:** " + ", ".join(d["fraud_signals"]))
    if d.get("line_items"):
        st.write("### Line items")
        st.table(d["line_items"])
    if d.get("calculation_breakdown"):
        st.write("### Calculation")
        st.code("\n".join(d["calculation_breakdown"]))

    st.write("### Trace")
    for e in tracer.as_list():
        tag = {"pass":"✓","fail":"✗","warn":"!","info":"·","error":"X"}.get(e["outcome"],"·")
        st.text(f"{tag} [{e['stage']}] {e['detail']}")


tab_submit, tab_evals, tab_arch = st.tabs(["📝 Submit a Claim",
                                           "🧪 Run Eval Suite",
                                           "🏗️  Architecture"])


# ============================================================
# Tab 1: Submit a Claim
# ============================================================
with tab_submit:
    st.subheader("Submit a claim")
    st.write("Fill in the member, claim, and document details. Hit *Process* to "
             "run the full pipeline.")

    col1, col2 = st.columns(2)
    members = policy.raw.get("members", [])
    with col1:
        member_options = [f"{m['member_id']} — {m['name']}" for m in members]
        sel = st.selectbox("Member", member_options)
        member_id = sel.split(" — ")[0]

        category = st.selectbox(
            "Claim category",
            ["CONSULTATION", "DIAGNOSTIC", "PHARMACY", "DENTAL", "VISION", "ALTERNATIVE_MEDICINE"],
        )

    with col2:
        treatment_date = st.date_input("Treatment date").isoformat()
        claimed_amount = st.number_input("Claimed amount (₹)", min_value=0.0,
                                         value=1500.0, step=100.0)
        hospital_name = st.text_input("Hospital / clinic name (optional)",
                                      help="If this is a network hospital "
                                           "(e.g. Apollo Hospitals), the network "
                                           "discount applies.")

    st.markdown("---")
    st.markdown("**Documents**")
    use_quick = st.checkbox("Use a quick fixture (no real file upload)",
                            value=True,
                            help="Tick this to fill in document content as JSON "
                                 "directly. Untick to upload real image/PDF files "
                                 "(only useful if ANTHROPIC_API_KEY is set).")
    documents: list[dict] = []

    if use_quick:
        n_docs = st.number_input("Number of documents", min_value=1, max_value=6, value=2)
        for i in range(int(n_docs)):
            with st.expander(f"Document {i+1}", expanded=(i == 0)):
                doc_type = st.selectbox(
                    "Type",
                    ["PRESCRIPTION", "HOSPITAL_BILL", "PHARMACY_BILL",
                     "LAB_REPORT", "DIAGNOSTIC_REPORT", "DISCHARGE_SUMMARY",
                     "DENTAL_REPORT"],
                    key=f"type_{i}",
                )
                quality = st.selectbox("Quality", ["GOOD", "DEGRADED", "UNREADABLE"],
                                       key=f"q_{i}")
                content_json = st.text_area(
                    "Content (JSON)",
                    value='{\n  "patient_name": "Rajesh Kumar",\n  "diagnosis": "Viral Fever",\n  "total": 1500\n}',
                    key=f"c_{i}",
                    height=150,
                )
                try:
                    content = json.loads(content_json)
                except Exception:
                    st.warning(f"Document {i+1}: content is not valid JSON; will be ignored.")
                    content = None
                documents.append({
                    "file_id": f"F{i+1:03d}",
                    "file_name": f"doc_{i+1}.json",
                    "actual_type": doc_type,
                    "quality": quality,
                    "content": content,
                })
    else:
        uploaded = st.file_uploader("Upload documents (image or PDF)",
                                    accept_multiple_files=True,
                                    type=["jpg", "jpeg", "png", "pdf"])
        if uploaded:
            tmp_dir = tempfile.mkdtemp(prefix="plum_")
            for i, uf in enumerate(uploaded):
                path = os.path.join(tmp_dir, uf.name)
                with open(path, "wb") as f:
                    f.write(uf.getvalue())
                doc_type = st.selectbox(
                    f"Declared type for {uf.name}",
                    ["PRESCRIPTION", "HOSPITAL_BILL", "PHARMACY_BILL",
                     "LAB_REPORT", "DIAGNOSTIC_REPORT", "DISCHARGE_SUMMARY",
                     "DENTAL_REPORT"],
                    key=f"upl_type_{i}",
                )
                documents.append({
                    "file_id": f"F{i+1:03d}",
                    "file_name": uf.name,
                    "actual_type": doc_type,
                    "file_path": path,
                })
            if not os.environ.get("ANTHROPIC_API_KEY"):
                st.info("ℹ️ ANTHROPIC_API_KEY not set — uploaded files will only be "
                        "used for declared-type checks, not OCR/extraction.")

    simulate_failure = st.checkbox("Simulate component failure (TC011)",
                                   value=False,
                                   help="Toggles a forced extractor failure for "
                                        "testing graceful degradation.")

    if st.button("🚀 Process claim", type="primary"):
        if not documents:
            st.error("Add at least one document.")
        else:
            claim_dict = {
                "member_id": member_id,
                "policy_id": policy.raw["policy_id"],
                "claim_category": category,
                "treatment_date": treatment_date,
                "claimed_amount": float(claimed_amount),
                "documents": documents,
                "hospital_name": hospital_name or None,
                "simulate_component_failure": simulate_failure,
                "submitted_at": treatment_date,  # treat as same-day for demo
            }
            claim = claim_from_dict(claim_dict)
            decision, tracer, verifier_result = run_pipeline(claim, policy)
            _render_decision(decision, tracer)


# ============================================================
# Tab 2: Eval suite
# ============================================================
with tab_evals:
    st.subheader("Run the 12 test cases")
    if st.button("Run all"):
        tcs = get_test_cases()
        results = []
        for tc in tcs["test_cases"]:
            results.append(evaluate_case(tc, policy))

        passed = sum(1 for r in results if r["matched"])
        total = len(results)
        st.metric("Result", f"{passed} / {total} passed")

        for r in results:
            with st.expander(f"{'✅' if r['matched'] else '❌'}  "
                             f"{r['case_id']} — {r['case_name']}",
                             expanded=not r["matched"]):
                if not r["matched"]:
                    st.error("Mismatch reasons:")
                    for reason in r["mismatch_reasons"]:
                        st.write(f"  • {reason}")
                d = r["decision"]
                cols = st.columns(4)
                cols[0].metric("Status", d["status"])
                cols[1].metric("Approved", f"₹{d['approved_amount']:,.0f}")
                cols[2].metric("Claimed", f"₹{d['claimed_amount']:,.0f}")
                cols[3].metric("Confidence", f"{d['confidence_score']}")
                st.write(f"**User message:** {d['user_message']}")
                if d.get("calculation_breakdown"):
                    st.code("\n".join(d["calculation_breakdown"]))
                with st.expander("Full trace"):
                    for e in r["trace_events"]:
                        tag = {"pass":"✓","fail":"✗","warn":"!","info":"·","error":"X"}.get(e["outcome"],"·")
                        st.text(f"{tag} [{e['stage']}] {e['detail']}")
                with st.expander("Expected"):
                    st.json(r["expected"])


# ============================================================
# Tab 3: Architecture (the deliverable doc)
# ============================================================
with tab_arch:
    arch_path = "ARCHITECTURE.md"
    if os.path.exists(arch_path):
        with open(arch_path, "r", encoding="utf-8") as f:
            st.markdown(f.read())
    else:
        st.info("ARCHITECTURE.md not found in project root.")


# End of app.py

