"""
Policy access layer. Wraps policy_terms.json behind typed lookup methods so
the rules engine never has to dig through nested JSON. If the policy schema
ever changes, this is the only file that needs to know.
"""

from __future__ import annotations
import json
from datetime import date, timedelta, datetime
from typing import Any, Optional


class Policy:
    """Wraps policy_terms.json with helpful lookups."""

    def __init__(self, raw: dict):
        self.raw = raw

    @classmethod
    def load(cls, path: str = "policy_terms.json") -> "Policy":
        with open(path, "r", encoding="utf-8") as f:
            return cls(json.load(f))

    # ---- Member lookup ----
    def member(self, member_id: str) -> Optional[dict]:
        for m in self.raw.get("members", []):
            if m["member_id"] == member_id:
                return m
        return None

    # ---- Coverage queries ----
    def category_rules(self, category: str) -> dict:
        """Return the rules for an opd category. Returns {} if not present."""
        return self.raw.get("opd_categories", {}).get(category.lower(), {})

    def document_requirements(self, category: str) -> dict:
        """Returns {'required': [...], 'optional': [...]}"""
        return self.raw.get("document_requirements", {}).get(category.upper(), {})

    def per_claim_limit(self) -> float:
        return float(self.raw.get("coverage", {}).get("per_claim_limit", 0))

    def sum_insured(self) -> float:
        return float(self.raw.get("coverage", {}).get("sum_insured_per_employee", 0))

    def annual_opd_limit(self) -> float:
        return float(self.raw.get("coverage", {}).get("annual_opd_limit", 0))

    def submission_deadline_days(self) -> int:
        return int(self.raw.get("submission_rules", {}).get("deadline_days_from_treatment", 30))

    def minimum_claim_amount(self) -> float:
        return float(self.raw.get("submission_rules", {}).get("minimum_claim_amount", 0))

    # ---- Waiting periods ----
    def initial_waiting_period_days(self) -> int:
        return int(self.raw.get("waiting_periods", {}).get("initial_waiting_period_days", 0))

    def specific_waiting_period(self, condition_key: str) -> Optional[int]:
        sp = self.raw.get("waiting_periods", {}).get("specific_conditions", {})
        return sp.get(condition_key)

    def specific_waiting_periods_all(self) -> dict:
        return self.raw.get("waiting_periods", {}).get("specific_conditions", {})

    # ---- Exclusions ----
    def general_exclusions(self) -> list[str]:
        return self.raw.get("exclusions", {}).get("conditions", [])

    def dental_excluded_procedures(self) -> list[str]:
        opd = self.raw.get("opd_categories", {}).get("dental", {})
        return opd.get("excluded_procedures", [])

    def dental_covered_procedures(self) -> list[str]:
        opd = self.raw.get("opd_categories", {}).get("dental", {})
        return opd.get("covered_procedures", [])

    def vision_excluded_items(self) -> list[str]:
        opd = self.raw.get("opd_categories", {}).get("vision", {})
        return opd.get("excluded_items", [])

    # ---- Pre-auth ----
    def high_value_pre_auth_tests(self) -> list[str]:
        return self.raw.get("opd_categories", {}).get("diagnostic", {}) \
            .get("high_value_tests_requiring_pre_auth", [])

    def pre_auth_threshold(self) -> float:
        return float(self.raw.get("opd_categories", {}).get("diagnostic", {}) \
            .get("pre_auth_threshold", 10000))

    # ---- Network ----
    def is_network_hospital(self, hospital_name: Optional[str]) -> bool:
        if not hospital_name:
            return False
        nh = self.raw.get("network_hospitals", [])
        h_low = hospital_name.lower()
        return any(name.lower() in h_low or h_low in name.lower() for name in nh)

    # ---- Fraud ----
    def fraud_thresholds(self) -> dict:
        return self.raw.get("fraud_thresholds", {})


def days_between(d1: str, d2: str) -> int:
    """Return days between two ISO dates (d2 - d1)."""
    a = datetime.strptime(d1, "%Y-%m-%d").date()
    b = datetime.strptime(d2, "%Y-%m-%d").date()
    return (b - a).days


def add_days(iso_date: str, days: int) -> str:
    """Return iso_date + days, as ISO date string."""
    d = datetime.strptime(iso_date, "%Y-%m-%d").date()
    return (d + timedelta(days=days)).isoformat()
