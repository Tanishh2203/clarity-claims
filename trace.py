"""
Observability. Every stage of the pipeline writes TraceEvents into a Tracer.
The final list of events for a claim is the audit log: it's what compliance
or a regulator would read to understand exactly what happened.

Confidence scoring is built from the same events. Each warning or error
carries a `confidence_impact` (a number between 0 and 1). The final
confidence is computed from the sum of those impacts at the end of the run,
not invented separately.
"""

from __future__ import annotations
import uuid
from datetime import datetime
from typing import Optional
from models import TraceEvent


class Tracer:
    """Collects trace events for a single claim run."""

    def __init__(self, trace_id: Optional[str] = None):
        self.trace_id = trace_id or f"TR_{uuid.uuid4().hex[:10]}"
        self.events: list[TraceEvent] = []
        self.confidence_penalty: float = 0.0  # sum of all confidence_impact

    def log(self, stage: str, action: str, outcome: str, detail: str,
            data: Optional[dict] = None, confidence_impact: float = 0.0) -> TraceEvent:
        evt = TraceEvent(
            stage=stage,
            action=action,
            outcome=outcome,
            detail=detail,
            data=data or {},
            timestamp=datetime.utcnow().isoformat() + "Z",
            confidence_impact=confidence_impact,
        )
        self.events.append(evt)
        self.confidence_penalty += max(0.0, confidence_impact)
        return evt

    def info(self, stage: str, detail: str, data: Optional[dict] = None):
        return self.log(stage, "info", "info", detail, data)

    def passed(self, stage: str, detail: str, data: Optional[dict] = None):
        return self.log(stage, "check", "pass", detail, data)

    def failed(self, stage: str, detail: str, data: Optional[dict] = None,
               confidence_impact: float = 0.0):
        return self.log(stage, "check", "fail", detail, data, confidence_impact)

    def warn(self, stage: str, detail: str, data: Optional[dict] = None,
             confidence_impact: float = 0.05):
        return self.log(stage, "check", "warn", detail, data, confidence_impact)

    def error(self, stage: str, detail: str, data: Optional[dict] = None,
              confidence_impact: float = 0.20):
        return self.log(stage, "exception", "error", detail, data, confidence_impact)

    def as_list(self) -> list[dict]:
        from dataclasses import asdict
        return [asdict(e) for e in self.events]

    def pretty(self) -> str:
        """Human-readable trace dump."""
        lines = [f"=== Trace {self.trace_id} ==="]
        for e in self.events:
            tag = {"pass": "✓", "fail": "✗", "warn": "!", "info": "·", "error": "X"}.get(e.outcome, "·")
            lines.append(f"  {tag} [{e.stage}] {e.detail}")
            if e.data:
                for k, v in e.data.items():
                    lines.append(f"        {k}: {v}")
        return "\n".join(lines)
