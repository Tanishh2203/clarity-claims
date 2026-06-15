"""
Unit tests for the Document Verifier gate.

Tests the three checks: required document types, readability, patient name
consistency. Each test exercises one failure mode and confirms the user_message
contains the actionable detail.
"""

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models import Claim, SubmittedDocument
from policy import Policy
from trace import Tracer
from verifier import verify_documents


def _policy() -> Policy:
    return Policy.load("policy_terms.json")


def _claim_with_docs(docs, category="CONSULTATION") -> Claim:
    return Claim(
        claim_id="TEST", member_id="EMP001", policy_id="POL-PLUM-2024-001",
        claim_category=category, treatment_date="2024-11-01",
        claimed_amount=1500.0, documents=docs,
    )


def test_required_documents_present_passes():
    docs = [
        SubmittedDocument(file_id="F1", actual_type="PRESCRIPTION", quality="GOOD"),
        SubmittedDocument(file_id="F2", actual_type="HOSPITAL_BILL", quality="GOOD"),
    ]
    result = verify_documents(_claim_with_docs(docs), _policy(), Tracer())
    assert result.passed is True


def test_missing_required_document_type_fails_with_specific_message():
    """TC001: 2 prescriptions, no hospital bill → fail naming both."""
    docs = [
        SubmittedDocument(file_id="F1", actual_type="PRESCRIPTION", quality="GOOD"),
        SubmittedDocument(file_id="F2", actual_type="PRESCRIPTION", quality="GOOD"),
    ]
    result = verify_documents(_claim_with_docs(docs), _policy(), Tracer())
    assert result.passed is False
    assert "HOSPITAL_BILL" in result.missing_required_types
    # Message names what was uploaded and what is missing
    assert "prescription" in result.user_message.lower()
    assert "hospital bill" in result.user_message.lower()


def test_unreadable_document_fails_with_resubmit_message():
    """TC002: an UNREADABLE bill identifies WHICH doc to re-upload."""
    docs = [
        SubmittedDocument(file_id="F1", file_name="rx.jpg",
                          actual_type="PRESCRIPTION", quality="GOOD"),
        SubmittedDocument(file_id="F2", file_name="bill.jpg",
                          actual_type="HOSPITAL_BILL", quality="UNREADABLE"),
    ]
    result = verify_documents(_claim_with_docs(docs), _policy(), Tracer())
    assert result.passed is False
    assert "F2" in result.unreadable_files
    # Message names the specific file and tells the user the others are fine
    assert "bill.jpg" in result.user_message or "hospital bill" in result.user_message.lower()
    assert "do not need to be re-uploaded" in result.user_message.lower()


def test_patient_name_mismatch_fails_naming_both_patients():
    """TC003: two different patient names → fail naming both."""
    docs = [
        SubmittedDocument(file_id="F1", actual_type="PRESCRIPTION", quality="GOOD",
                          content={"patient_name": "Anjali Sharma"}),
        SubmittedDocument(file_id="F2", actual_type="HOSPITAL_BILL", quality="GOOD",
                          content={"patient_name": "Rajesh Kumar"}),
    ]
    result = verify_documents(_claim_with_docs(docs), _policy(), Tracer())
    assert result.passed is False
    assert len(result.patient_name_mismatches) == 2
    assert "anjali" in result.user_message.lower()
    assert "rajesh" in result.user_message.lower()


def test_patient_name_consistency_passes_with_honorifics():
    """'Mr. Rajesh Kumar' and 'Rajesh Kumar' should be considered the same person."""
    docs = [
        SubmittedDocument(file_id="F1", actual_type="PRESCRIPTION", quality="GOOD",
                          content={"patient_name": "Mr. Rajesh Kumar"}),
        SubmittedDocument(file_id="F2", actual_type="HOSPITAL_BILL", quality="GOOD",
                          content={"patient_name": "Rajesh Kumar"}),
    ]
    result = verify_documents(_claim_with_docs(docs), _policy(), Tracer())
    assert result.passed is True
