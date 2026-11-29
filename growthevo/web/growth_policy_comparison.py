"""Prospective, immutable, non-serving comparison of two frozen shadow policies."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from math import fsum, sqrt
from typing import Any

from growthevo.models import Channel

from .decisioning import ACTION_REGISTRY
from .growth_policy_registry import ShadowPolicyRegistry, _digest
from .growth_store import GrowthConflict, GrowthMissing, GrowthStore
from .growth_uplift import CONTROL, STRATA, TREATMENT_LABEL, VERSION, WINDOW, collect_binary_rows


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _choices(record: dict[str, Any]) -> dict[str, str]:
    report = record["report"]
    target = report["target_action_id"]
    if report["model_version"] != VERSION or report["feature_version"] != "observed-v1":
        raise GrowthConflict("incompatible shadow policy protocol")
    choices = {row["stratum"]: row["shadow_action_id"] for row in report["strata"]}
    if (len(report["strata"]) != len(STRATA) or set(choices) != set(STRATA)
            or any(action not in {CONTROL, target} for action in choices.values())):
        raise GrowthConflict("invalid frozen shadow policy")
    return choices


class ShadowPolicyComparison:
    """Freeze a comparison before enrollment; never choose or deploy a winner."""

    def __init__(self, store: GrowthStore, scope: str):
        self.store, self.scope = store, scope

    @staticmethod
    def _read(tx: Any, comparison_id: str, allow_synthetic: bool) -> dict[str, Any]:
        record = tx.get("shadow_comparisons", comparison_id)
        if record is None or (record["plan"]["synthetic"] and not allow_synthetic):
            raise GrowthMissing("shadow comparison not found")
        if _digest(record["plan"]) != record["plan_digest"]:
            raise GrowthConflict("comparison plan digest mismatch")
        if record["report"] is not None and _digest(record["report"]) != record["report_digest"]:
            raise GrowthConflict("comparison report digest mismatch")
        return record

    def create(self, comparison_id: str, champion_version: str, challenger_version: str,
               *, allow_synthetic: bool = False) -> dict[str, Any]:
        if champion_version == challenger_version:
            raise GrowthConflict("comparison requires two distinct versions")

        def write(tx: Any) -> dict[str, Any]:
            previous = tx.get("shadow_comparisons", comparison_id)
            if previous is not None:
                record = self._read(tx, comparison_id, allow_synthetic)
                if (record["plan"]["champion_version"], record["plan"]["challenger_version"]) != (
                        champion_version, challenger_version):
                    raise GrowthConflict("comparison ID reused with different versions")
                return record
            champion, challenger = (
                ShadowPolicyRegistry._read(tx, version, allow_synthetic=allow_synthetic)
                for version in (champion_version, challenger_version)
            )
            for record in (champion, challenger):
                if record["status"] != "reviewed_diagnostic" or record["report"]["status"] != "shadow_diagnostic_only":
                    raise GrowthConflict("both versions must have reviewed diagnostics")
            if champion["request"] != challenger["request"]:
                raise GrowthConflict("versions must share action, placement and source")
            target = champion["request"]["target_action_id"]
            c, t = _choices(champion), _choices(challenger)
            if c == t:
                raise GrowthConflict("frozen policies are identical")
            start = _now()
            end = start + timedelta(days=30)
            plan = {
                "protocol": "prospective-binary-comparison-v1",
                "champion_version": champion_version, "challenger_version": challenger_version,
                "champion_digest": champion["report_digest"], "challenger_digest": challenger["report_digest"],
                "champion_actions": c, "challenger_actions": t,
                **champion["request"],
                "enrollment_start": start.isoformat(), "enrollment_end": end.isoformat(),
                "evaluation_not_before": (end + WINDOW).isoformat(),
                "nominal_action_cost": ACTION_REGISTRY[target].cost,
                "minimum_units": 40, "minimum_arm_units": 10, "minimum_ess": 10,
                "minimum_disagreement_arm_units": 10,
            }
            record = {"comparison_id": comparison_id, "plan": plan, "plan_digest": _digest(plan),
                      "status": "collecting", "report": None, "report_digest": None,
                      "promotion_allowed": False, "serving_enabled": False}
            tx.put("shadow_comparisons", comparison_id, record, new=True)
            return record
        return self.store.run(self.scope, write, write=True)

    def detail(self, comparison_id: str, *, allow_synthetic: bool = False) -> dict[str, Any]:
        return self.store.run(self.scope, lambda tx: self._read(tx, comparison_id, allow_synthetic))

    def list(self, *, offset: int = 0, limit: int = 20,
             allow_synthetic: bool = False, status: str = "all",
             origin: str = "all") -> dict[str, Any]:
        if status not in {"all", "collecting", "finalized"} or origin not in {"all", "observed", "synthetic"}:
            raise ValueError("invalid comparison filter")
        if offset < 0 or not 1 <= limit <= 100:
            raise ValueError("invalid comparison page")

        def read(tx: Any) -> dict[str, Any]:
            records = sorted((r for r in tx.all("shadow_comparisons")
                              if (allow_synthetic or not r["plan"]["synthetic"])
                              and (status == "all" or r["status"] == status)
                              and (origin == "all" or r["plan"]["synthetic"] == (origin == "synthetic"))),
                             key=lambda r: (r["plan"]["enrollment_start"], r["comparison_id"]), reverse=True)
            return {"total": len(records), "offset": offset, "limit": limit,
                    "items": [self._read(tx, r["comparison_id"], allow_synthetic)
                              for r in records[offset:offset + limit]]}
        return self.store.run(self.scope, read)

    def finalize(self, comparison_id: str, *, allow_synthetic: bool = False) -> dict[str, Any]:
        def write(tx: Any) -> dict[str, Any]:
            record = self._read(tx, comparison_id, allow_synthetic)
            if record["report"] is not None:
                return record
            plan = record["plan"]
            now = _now()
            if now < datetime.fromisoformat(plan["evaluation_not_before"]):
                raise GrowthConflict("prospective observation window has not matured")
            for label in ("champion", "challenger"):
                version = ShadowPolicyRegistry._read(tx, plan[label + "_version"],
                                                     allow_synthetic=allow_synthetic)
                if version["status"] != "reviewed_diagnostic" or version["report_digest"] != plan[label + "_digest"]:
                    raise GrowthConflict("source version is no longer eligible for comparison")
            rows, excluded = collect_binary_rows(
                tx, plan["target_action_id"], plan["placement"], plan["synthetic"], now,
                enrollment_start=datetime.fromisoformat(plan["enrollment_start"]),
                enrollment_end=datetime.fromisoformat(plan["enrollment_end"]))
            n = len(rows)
            arm_counts = Counter(row.action for _, _, row in rows)
            disagreement_counts = Counter()
            cw, tw, cp, tp, cost_diff = [], [], [], [], []
            cost = plan["nominal_action_cost"]
            for _, stratum, row in rows:
                a = TREATMENT_LABEL if plan["champion_actions"][stratum] != CONTROL else Channel.NO_TREATMENT
                b = TREATMENT_LABEL if plan["challenger_actions"][stratum] != CONTROL else Channel.NO_TREATMENT
                if a is not b:
                    disagreement_counts[row.action] += 1
                w1 = float(row.action is a) / row.action_propensities[a]
                w2 = float(row.action is b) / row.action_propensities[b]
                cw.append(w1)
                tw.append(w2)
                cp.append(w1 * row.outcome)
                tp.append(w2 * row.outcome)
                cost_diff.append(cost * (int(b is TREATMENT_LABEL) - int(a is TREATMENT_LABEL)))

            def ess(weights: list[float]) -> float:
                denominator = fsum(w*w for w in weights)
                return fsum(weights)**2 / denominator if denominator else 0.0

            report = {
                "as_of": now.isoformat(), "eligible_units": n, "excluded": dict(excluded),
                "treatment_units": arm_counts[TREATMENT_LABEL], "control_units": arm_counts[Channel.NO_TREATMENT],
                "disagreement_units": sum(disagreement_counts.values()),
                "disagreement_treatment_units": disagreement_counts[TREATMENT_LABEL],
                "disagreement_control_units": disagreement_counts[Channel.NO_TREATMENT],
                "champion_ess": ess(cw), "challenger_ess": ess(tw),
                "estimate": None, "causal_claim": False, "promotion_allowed": False,
            }
            if excluded["missing_outcome_ingestion_time"] or excluded["weak_overlap"]:
                report["status"] = "insufficient_integrity_or_overlap"
            elif (n < plan["minimum_units"] or min(arm_counts[a] for a in (TREATMENT_LABEL, Channel.NO_TREATMENT)) < plan["minimum_arm_units"]
                  or min(report["champion_ess"], report["challenger_ess"]) < plan["minimum_ess"]
                  or min(disagreement_counts[a] for a in (TREATMENT_LABEL, Channel.NO_TREATMENT)) < plan["minimum_disagreement_arm_units"]):
                report["status"] = "insufficient_evidence"
            else:
                differences = [b-a for a,b in zip(cp,tp,strict=True)]
                delta = fsum(differences)/n
                se = sqrt(fsum((v-delta)**2 for v in differences)/(n-1)/n)
                report["status"] = "diagnostic_only"
                report["estimate"] = {
                    "champion_ips_rate": fsum(cp)/n, "challenger_ips_rate": fsum(tp)/n,
                    "difference_pp": 100*delta, "approximate_95_interval_pp": [100*(delta-1.96*se), 100*(delta+1.96*se)],
                    "nominal_cost_difference_per_assignment": fsum(cost_diff)/n,
                }
            report["evaluation_fingerprint"] = _digest([
                record["plan_digest"],
                [(at.isoformat(), s, r.unit_id, r.group_id, r.action.value, r.outcome,
                  sorted((a.value, p) for a,p in r.action_propensities.items())) for at,s,r in rows],
            ])
            updated = {**record, "status": "finalized", "report": report,
                       "report_digest": _digest(report)}
            tx.put("shadow_comparisons", comparison_id, updated)
            return updated
        return self.store.run(self.scope, write, write=True)
