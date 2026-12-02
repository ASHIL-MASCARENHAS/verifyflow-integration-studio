"""Deterministic simulated decision engine (no ML/AI claims; synthetic rules only)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SimulatedDecisionResult:
    decision: str
    confidence_band: str
    reason: str
    risk_signals: list[dict[str, Any]]
    simulation_notice: str = (
        "SIMULATED DECISION — deterministic sandbox rules engine for integration testing; synthetic data only."
    )


_DECISION_RULES: dict[str, SimulatedDecisionResult] = {
    "low": SimulatedDecisionResult(
        decision="approved",
        confidence_band="simulated_high",
        reason="All synthetic document format and simulated watchlist rules passed.",
        risk_signals=[
            {
                "code": "SYNTH_DOC_SCHEMA_PASS",
                "severity": "info",
                "label": "Synthetic document template checks passed",
            },
            {
                "code": "SYNTH_WATCHLIST_CLEAR",
                "severity": "info",
                "label": "No simulated watchlist or velocity flags",
            },
        ],
    ),
    "medium": SimulatedDecisionResult(
        decision="manual_review",
        confidence_band="simulated_medium",
        reason="Simulated borderline quality and metadata variance rules triggered analyst review.",
        risk_signals=[
            {
                "code": "SYNTH_CAPTURE_GLARE_WARN",
                "severity": "warning",
                "label": "Simulated capture clarity below auto-approval threshold",
            },
            {
                "code": "SYNTH_METADATA_VARIANCE",
                "severity": "warning",
                "label": "Simulated auxiliary field variance flagged for manual review",
            },
        ],
    ),
    "high": SimulatedDecisionResult(
        decision="rejected",
        confidence_band="simulated_low",
        reason="Simulated high-risk integrity rule triggered automatic rejection.",
        risk_signals=[
            {
                "code": "SYNTH_TAMPER_RULE_HIT",
                "severity": "critical",
                "label": "Simulated document tamper rule triggered",
            },
            {
                "code": "SYNTH_VELOCITY_RULE_HIT",
                "severity": "critical",
                "label": "Simulated repeated reference velocity rule triggered",
            },
        ],
    ),
}


def evaluate_simulated_risk(simulated_risk: str) -> SimulatedDecisionResult:
    return _DECISION_RULES.get(simulated_risk, _DECISION_RULES["medium"])
