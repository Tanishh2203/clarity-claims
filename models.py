"""
Data contracts. Every piece of data that crosses a component boundary is
defined here. If a component takes or returns a shape that isn't in this
file, it's a bug.

Dataclasses are used instead of Pydantic to keep the rules engine
dependency-free. Validation at the API boundary happens in the orchestrator
and in `claim_from_dict` at the bottom of this file.
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Optional


# ---------- Enums (a fixed, small set of allowed values) ----------

class ClaimCategory(str, Enum):
    CONSULTATION = "CONSULTATION"
    DIAGNOSTIC = "DIAGNOSTIC"
    PHARMACY = "PHARMACY"
    DENTAL = "DENTAL"
    VISION = "VISION"
    ALTERNATIVE_MEDICINE = "ALTERNATIVE_MEDICINE"


class DocumentType(str, Enum):
    PRESCRIPTION = "PRESCRIPTION"
    HOSPITAL_BILL = "HOSPITAL_BILL"
    PHARMACY_BILL = "PHARMACY_BILL"
    LAB_REPORT = "LAB_REPORT"
    DIAGNOSTIC_REPORT = "DIAGNOSTIC_REPORT"
    DISCHARGE_SUMMARY = "DISCHARGE_SUMMARY"
    DENTAL_REPORT = "DENTAL_REPORT"
    UNKNOWN = "UNKNOWN"


class DocumentQuality(str, Enum):
    GOOD = "GOOD"
    DEGRADED = "DEGRADED"      # readable but with low-confidence fields
    UNREADABLE = "UNREADABLE"  # cannot extract reliably


class DecisionStatus(str, Enum):
    APPROVED = "APPROVED"
    PARTIAL = "PARTIAL"
    REJECTED = "REJECTED"
    MANUAL_REVIEW = "MANUAL_REVIEW"
    NEEDS_RESUBMISSION = "NEEDS_RESUBMISSION"  # for early stop (TC001-003)


# ---------- Input: what the claim submission looks like ----------

@dataclass
class SubmittedDocument:
    """A document as it arrives. Either with a file path (real upload) or with
    pre-extracted `content` (used in the test cases and by the offline pipeline)."""
    file_id: str
    file_name: Optional[str] = None
    file_path: Optional[str] = None           # path to actual file, if any
    actual_type: Optional[str] = None         # declared/known type, if any
    quality: Optional[str] = None             # GOOD / DEGRADED / UNREADABLE if known
    content: Optional[dict] = None            # pre-extracted JSON, if any
    patient_name_on_doc: Optional[str] = None # used by TC003


@dataclass
class Claim:
    """A claim submission as received from the UI / API."""
    claim_id: str
    member_id: str
    policy_id: str
    claim_category: str                       # one of ClaimCategory
    treatment_date: str                       # ISO date YYYY-MM-DD
    claimed_amount: float
    documents: list[SubmittedDocument]
    hospital_name: Optional[str] = None
    ytd_claims_amount: float = 0.0            # year-to-date claims so far
    claims_history: list[dict] = field(default_factory=list)  # for fraud signals
    submitted_at: Optional[str] = None        # ISO timestamp
    simulate_component_failure: bool = False  # for TC011

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


# ---------- Intermediate: what each component produces ----------

@dataclass
class ExtractedDocument:
    """The output of the Extractor for one document."""
    file_id: str
    detected_type: str                # one of DocumentType
    declared_type: Optional[str]
    quality: str                      # one of DocumentQuality
    patient_name: Optional[str] = None
    doctor_name: Optional[str] = None
    doctor_registration: Optional[str] = None
    diagnosis: Optional[str] = None
    treatment: Optional[str] = None
    medicines: list[str] = field(default_factory=list)
    line_items: list[dict] = field(default_factory=list)   # [{description, amount}]
    total_amount: Optional[float] = None
    hospital_name: Optional[str] = None
    date: Optional[str] = None
    tests_ordered: list[str] = field(default_factory=list)
    raw_content: Optional[dict] = None          # what the test case gave us
    field_confidence: dict[str, float] = field(default_factory=dict)


@dataclass
class VerifierResult:
    """The output of the Document Verifier — the gate before any decision."""
    passed: bool
    user_message: Optional[str] = None        # specific, actionable message if not passed
    missing_required_types: list[str] = field(default_factory=list)
    uploaded_types: list[str] = field(default_factory=list)
    unreadable_files: list[str] = field(default_factory=list)
    patient_name_mismatches: list[dict] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


# ---------- Output: the final decision ----------

@dataclass
class LineItemDecision:
    description: str
    claimed_amount: float
    approved_amount: float
    status: str                 # APPROVED / REJECTED / PARTIAL
    reason: Optional[str] = None


@dataclass
class Decision:
    """The final, explainable claim decision."""
    claim_id: str
    status: str                                 # one of DecisionStatus
    approved_amount: float
    claimed_amount: float
    reasons: list[str] = field(default_factory=list)        # short reason codes
    user_message: str = ""                                  # human-readable summary
    line_items: list[LineItemDecision] = field(default_factory=list)
    calculation_breakdown: list[str] = field(default_factory=list)   # step-by-step math
    confidence_score: float = 0.0
    degraded: bool = False
    fraud_signals: list[str] = field(default_factory=list)
    trace_id: Optional[str] = None


# ---------- Trace event ----------

@dataclass
class TraceEvent:
    """One step in the pipeline's reasoning. The full list of these IS the audit log."""
    stage: str             # e.g. "intake", "verifier", "extractor", "decision.waiting_period"
    action: str            # e.g. "check", "extract", "calculate", "skip"
    outcome: str           # "pass", "fail", "warn", "info", "error"
    detail: str            # human-readable detail
    data: dict = field(default_factory=dict)
    timestamp: Optional[str] = None
    confidence_impact: float = 0.0  # how much this event lowers final confidence (0 = none)


# ---------- Helpers ----------

def claim_from_dict(d: dict) -> Claim:
    """Build a Claim from a plain dict (e.g. JSON test case input).
    Auto-generates claim_id if missing."""
    import uuid
    docs = [
        SubmittedDocument(
            file_id=doc.get("file_id", f"F_{i}"),
            file_name=doc.get("file_name"),
            file_path=doc.get("file_path"),
            actual_type=doc.get("actual_type"),
            quality=doc.get("quality"),
            content=doc.get("content"),
            patient_name_on_doc=doc.get("patient_name_on_doc"),
        )
        for i, doc in enumerate(d.get("documents", []))
    ]
    return Claim(
        claim_id=d.get("claim_id", f"CLM_{uuid.uuid4().hex[:8]}"),
        member_id=d["member_id"],
        policy_id=d["policy_id"],
        claim_category=d["claim_category"],
        treatment_date=d["treatment_date"],
        claimed_amount=float(d["claimed_amount"]),
        documents=docs,
        hospital_name=d.get("hospital_name"),
        ytd_claims_amount=float(d.get("ytd_claims_amount", 0.0)),
        claims_history=d.get("claims_history", []),
        submitted_at=d.get("submitted_at"),
        simulate_component_failure=bool(d.get("simulate_component_failure", False)),
    )
