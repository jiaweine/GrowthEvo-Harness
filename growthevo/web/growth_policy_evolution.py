"""Evidence-bound growth-policy improvement proposals, not operator-policy patches."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .growth_policy_comparison import ShadowPolicyComparison
from .growth_policy_registry import _digest
from .growth_store import GrowthConflict, GrowthMissing, GrowthStore

PROTOCOL = "shadow-growth-evolution-v1"


def _findings(plan: dict[str, Any], report: dict[str, Any]) -> list[dict[str, str]]:
    """Fixed diagnostic rules; never derive a causal or deployment decision."""
    findings = []

    def add(code: str, next_step: str) -> None:
        findings.append({"code": code, "next_step": next_step})

    excluded = report["excluded"]
    if excluded.get("missing_outcome_ingestion_time", 0):
        add("outcome_provenance", "repair_event_ingestion_provenance")
    if excluded.get("weak_overlap", 0):
        add("weak_overlap", "design_supported_randomized_logging")
    if excluded.get("missing_feature_context", 0):
        add("missing_features", "audit_predecision_feature_capture")
    if excluded.get("late_outcome_events", 0):
        add("late_outcomes", "audit_outcome_latency")
    if (report["eligible_units"] < plan["minimum_units"]
            or min(report["treatment_units"], report["control_units"]) < plan["minimum_arm_units"]
            or min(report["champion_ess"], report["challenger_ess"]) < plan["minimum_ess"]):
        add("sample_support", "plan_power_and_collect_new_units")
    if min(report["disagreement_treatment_units"], report["disagreement_control_units"]) < plan["minimum_disagreement_arm_units"]:
        add("disagreement_support", "design_new_comparison_with_disagreement_support")
    estimate = report["estimate"]
    if report["status"] == "diagnostic_only" and estimate is not None:
        lo, hi = estimate["approximate_95_interval_pp"]
        if hi <= 0:
            add("unfavorable_diagnostic", "reconsider_candidate_rules")
        elif lo <= 0:
            add("uncertain_diagnostic", "plan_independent_validation")
        else:
            add("positive_diagnostic_unverified", "independent_validation_and_safety_review")
        if estimate["nominal_cost_difference_per_assignment"] > 0:
            add("higher_nominal_cost", "validate_real_cost_and_incremental_value")
    if not findings:
        add("unresolved_evidence", "independent_evidence_review")
    return findings


class GrowthPolicyEvolution:
    """Store traceable follow-up work, with no mutation of either online policy."""

    def __init__(self, store: GrowthStore, scope: str):
        self.store, self.scope = store, scope

    def _read(self, tx: Any, candidate_id: str) -> dict[str, Any]:
        record = tx.get("growth_evolution_candidates", candidate_id)
        if record is None:
            raise GrowthMissing("growth improvement candidate not found")
        if _digest(record["proposal"]) != record["proposal_digest"]:
            raise GrowthConflict("growth improvement proposal digest mismatch")
        return record

    def analyze(self, comparison_id: str) -> dict[str, Any]:
        def write(tx: Any) -> dict[str, Any]:
            source = ShadowPolicyComparison._read(tx, comparison_id, False)
            if source["status"] != "finalized" or source["report"] is None:
                raise GrowthConflict("comparison must have a finalized observed report")
            candidate_id = "growth_evo_" + _digest([PROTOCOL, comparison_id, source["report_digest"]])[:32]
            existing = tx.get("growth_evolution_candidates", candidate_id)
            if existing is not None:
                return self._read(tx, candidate_id)
            plan, report = source["plan"], source["report"]
            proposal = {
                "protocol": PROTOCOL, "source_comparison_id": comparison_id,
                "source_report_digest": source["report_digest"], "source_plan_digest": source["plan_digest"],
                "source_status": report["status"], "target_action_id": plan["target_action_id"],
                "placement": plan["placement"], "source": "observed",
                "eligible_units": report["eligible_units"],
                "findings": _findings(plan, report),
                "requires_independent_validation": True, "causal_claim": False,
            }
            now = datetime.now(timezone.utc).isoformat()
            record = {
                "candidate_id": candidate_id, "proposal": proposal,
                "proposal_digest": _digest(proposal), "created_at": now,
                "status": "pending_review", "revision": 0,
                "history": [{"action": "analyzed", "revision": 0, "at": now}],
                "promotion_allowed": False, "serving_enabled": False,
            }
            tx.put("growth_evolution_candidates", candidate_id, record, new=True)
            return record
        return self.store.run(self.scope, write, write=True)

    def list(self, *, offset: int = 0, limit: int = 20) -> dict[str, Any]:
        if offset < 0 or not 1 <= limit <= 100:
            raise ValueError("invalid growth evolution page")

        def read(tx: Any) -> dict[str, Any]:
            records = sorted(tx.all("growth_evolution_candidates"),
                             key=lambda row: (row["created_at"], row["candidate_id"]), reverse=True)
            return {"items": [self._read(tx, row["candidate_id"]) for row in records[offset:offset + limit]],
                    "total": len(records), "offset": offset, "limit": limit}
        return self.store.run(self.scope, read)

    def detail(self, candidate_id: str) -> dict[str, Any]:
        return self.store.run(self.scope, lambda tx: self._read(tx, candidate_id))

    def review(self, candidate_id: str, action: str, reason: str, expected_revision: int) -> dict[str, Any]:
        if action not in {"accept_for_investigation", "dismiss"} or not 5 <= len(reason.strip()) <= 1000:
            raise ValueError("invalid growth improvement review")

        def write(tx: Any) -> dict[str, Any]:
            record = self._read(tx, candidate_id)
            if record["revision"] != expected_revision or record["status"] != "pending_review":
                raise GrowthConflict("growth improvement review changed or already completed")
            revision = expected_revision + 1
            updated = {**record, "revision": revision,
                       "status": "investigation_requested" if action == "accept_for_investigation" else "dismissed",
                       "history": record["history"] + [{
                           "action": action, "reason": reason.strip(), "revision": revision,
                           "at": datetime.now(timezone.utc).isoformat(), "actor_scope": self.scope,
                           "proposal_digest": record["proposal_digest"],
                       }]}
            tx.put("growth_evolution_candidates", candidate_id, updated)
            return updated
        return self.store.run(self.scope, write, write=True)
