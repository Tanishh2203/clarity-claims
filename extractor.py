"""
Document extraction. Three paths, tried in order per document:

  1. If the SubmittedDocument already has a `content` dict (a test fixture
     with pre-extracted data), normalise that into an ExtractedDocument.

  2. If there's a real file path and ANTHROPIC_API_KEY is set in the
     environment, call Claude with vision. The LLM returns JSON; we parse it
     and map into ExtractedDocument. Any failure falls through to path 3.

  3. Last resort: trust the declared document type only. Mark the document as
     DEGRADED. Log a confidence penalty against the run.

The 12 test cases use path 1, so the eval suite is fully offline and
deterministic. Path 2 is only used by the Streamlit UI when a real image or
PDF is uploaded.
"""

from __future__ import annotations
from typing import Optional
from models import Claim, SubmittedDocument, ExtractedDocument
from trace import Tracer
import os


def extract_all(claim: Claim, tracer: Tracer) -> list[ExtractedDocument]:
    """Extract structured info from every document on a claim."""
    results: list[ExtractedDocument] = []
    for d in claim.documents:
        results.append(extract_one(d, tracer))
    return results


def extract_one(doc: SubmittedDocument, tracer: Tracer) -> ExtractedDocument:
    """Extract a single document. Tries LLM if applicable, falls back to offline."""

    # Offline path: content already provided.
    if doc.content is not None:
        ed = _from_provided_content(doc)
        tracer.passed(
            "extractor.offline",
            f"Used provided content for {doc.file_id} (type={ed.detected_type})",
            {"file_id": doc.file_id, "fields_present": list((doc.content or {}).keys())},
        )
        return ed

    # LLM path: only used when a file is uploaded for real.
    if doc.file_path and os.environ.get("ANTHROPIC_API_KEY"):
        try:
            from llm import extract_document_with_claude
            ed = extract_document_with_claude(doc)
            tracer.passed(
                "extractor.llm",
                f"Claude extracted document {doc.file_id} (type={ed.detected_type}, quality={ed.quality})",
                {"file_id": doc.file_id},
            )
            return ed
        except Exception as e:
            tracer.error(
                "extractor.llm",
                f"Claude extraction failed for {doc.file_id}: {e}. Falling back to declared type only.",
                {"file_id": doc.file_id, "error": str(e)},
                confidence_impact=0.20,
            )

    # Last resort: trust the declared type but mark as low-confidence.
    tracer.warn(
        "extractor.fallback",
        f"No content and no LLM available for {doc.file_id}. Using declared type only.",
        {"file_id": doc.file_id, "declared_type": doc.actual_type},
        confidence_impact=0.10,
    )
    return ExtractedDocument(
        file_id=doc.file_id,
        detected_type=(doc.actual_type or "UNKNOWN").upper(),
        declared_type=doc.actual_type,
        quality=(doc.quality or "DEGRADED").upper(),
    )


def _from_provided_content(doc: SubmittedDocument) -> ExtractedDocument:
    """Map the {content: {...}} test-case shape to ExtractedDocument."""
    c = doc.content or {}
    line_items = c.get("line_items") or []
    return ExtractedDocument(
        file_id=doc.file_id,
        detected_type=(doc.actual_type or "UNKNOWN").upper(),
        declared_type=doc.actual_type,
        quality=(doc.quality or "GOOD").upper(),
        patient_name=c.get("patient_name") or doc.patient_name_on_doc,
        doctor_name=c.get("doctor_name"),
        doctor_registration=c.get("doctor_registration"),
        diagnosis=c.get("diagnosis"),
        treatment=c.get("treatment"),
        medicines=c.get("medicines") or [],
        line_items=line_items,
        total_amount=float(c["total"]) if c.get("total") is not None else None,
        hospital_name=c.get("hospital_name"),
        date=c.get("date"),
        tests_ordered=c.get("tests_ordered") or [],
        raw_content=c,
        field_confidence={k: 1.0 for k in c.keys()},
    )
