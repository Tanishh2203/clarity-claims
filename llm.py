"""
Claude API wrapper.

Used only when ANTHROPIC_API_KEY is set AND a real file is uploaded. The eval
harness and unit tests never reach this file. The rules
engine must be deterministic and testable without network access.

The prompt asks Claude to return STRICT JSON conforming to a schema. We then
parse that JSON and map to ExtractedDocument. If anything fails (timeout, bad
JSON, schema mismatch), the caller catches the exception and falls back.
"""

from __future__ import annotations
import os
import json
import base64
import mimetypes
from models import SubmittedDocument, ExtractedDocument


EXTRACTION_SYSTEM_PROMPT = """You are a medical document extractor for an Indian health insurance system.
You will be shown a single medical document (prescription, hospital bill, pharmacy bill,
lab report, etc). Return STRICT JSON only, no prose, conforming exactly to this schema:

{
  "detected_type": "PRESCRIPTION|HOSPITAL_BILL|PHARMACY_BILL|LAB_REPORT|DIAGNOSTIC_REPORT|DISCHARGE_SUMMARY|DENTAL_REPORT|UNKNOWN",
  "quality": "GOOD|DEGRADED|UNREADABLE",
  "patient_name": "string or null",
  "doctor_name": "string or null",
  "doctor_registration": "string or null (e.g. KA/45678/2015)",
  "diagnosis": "string or null",
  "treatment": "string or null",
  "medicines": ["list of medicine names with dosages"],
  "tests_ordered": ["list of tests if prescription"],
  "line_items": [{"description": "string", "amount": number}],
  "total_amount": number or null,
  "hospital_name": "string or null",
  "date": "YYYY-MM-DD or null",
  "field_confidence": {"field_name": float between 0 and 1}
}

Real Indian medical documents are messy. You will see:
- Handwritten prescriptions (often the entire Rx is in cursive; do your best, drop fields you genuinely can't read)
- Pre-printed templates with handwritten fill-ins
- Rubber stamps placed over text (signature stamps, "PAID" stamps, hospital seals over registration numbers)
- Phone photos with skew, glare, low contrast, or partial shadows
- Multilingual content (Hindi / Tamil / Telugu mixed with English) - extract the English fields and the English equivalents of names where obvious
- Indian medical shorthand: T2DM=Type 2 Diabetes, HTN=Hypertension, COPD, etc. Expand these in `diagnosis`.

Rules:
- If a stamp obscures a field (e.g. a registration number), set the field to null and lower its field_confidence. Do not guess.
- If the whole document is unreadable, set quality=UNREADABLE and leave most fields null.
- If you can read most fields but a few are obscured, set quality=DEGRADED and populate field_confidence accordingly.
- Otherwise set quality=GOOD.
- Convert non-ISO dates to YYYY-MM-DD.
- Do not invent. If a field is not visible, set it to null.
"""


def extract_document_with_claude(doc: SubmittedDocument) -> ExtractedDocument:
    """Call Claude on the document. Raises on failure; caller handles."""
    from anthropic import Anthropic  # imported lazily so offline path doesn't need it

    if not doc.file_path or not os.path.exists(doc.file_path):
        raise FileNotFoundError(f"No file at {doc.file_path}")

    client = Anthropic()

    # Read the file and base64-encode it
    with open(doc.file_path, "rb") as f:
        data = f.read()
    b64 = base64.standard_b64encode(data).decode("utf-8")
    mime, _ = mimetypes.guess_type(doc.file_path)
    if not mime:
        mime = "image/jpeg"

    if mime.startswith("image/"):
        content_block = {
            "type": "image",
            "source": {"type": "base64", "media_type": mime, "data": b64},
        }
    elif mime == "application/pdf":
        content_block = {
            "type": "document",
            "source": {"type": "base64", "media_type": "application/pdf", "data": b64},
        }
    else:
        raise ValueError(f"Unsupported document type: {mime}")

    resp = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        system=EXTRACTION_SYSTEM_PROMPT,
        messages=[{
            "role": "user",
            "content": [
                content_block,
                {"type": "text",
                 "text": "Extract this document. Return ONLY the JSON object, nothing else."},
            ],
        }],
    )

    text = "".join(block.text for block in resp.content if hasattr(block, "text"))
    # Strip optional code fences
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    parsed = json.loads(text)

    return ExtractedDocument(
        file_id=doc.file_id,
        detected_type=parsed.get("detected_type") or (doc.actual_type or "UNKNOWN"),
        declared_type=doc.actual_type,
        quality=parsed.get("quality") or "GOOD",
        patient_name=parsed.get("patient_name"),
        doctor_name=parsed.get("doctor_name"),
        doctor_registration=parsed.get("doctor_registration"),
        diagnosis=parsed.get("diagnosis"),
        treatment=parsed.get("treatment"),
        medicines=parsed.get("medicines") or [],
        line_items=parsed.get("line_items") or [],
        total_amount=parsed.get("total_amount"),
        hospital_name=parsed.get("hospital_name"),
        date=parsed.get("date"),
        tests_ordered=parsed.get("tests_ordered") or [],
        raw_content=parsed,
        field_confidence=parsed.get("field_confidence") or {},
    )