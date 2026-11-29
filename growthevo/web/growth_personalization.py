"""Bounded online personalization driven by real, matured outcome events.

This is an observable contextual policy service, not an unvalidated CATE model
promotion. Cold-start decisions randomize safely; matured outcome data can
shift subsequent treatment allocation while keeping a control arm. Decisions
and actual exposures are separate durable records.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from math import fsum, isfinite, sqrt
from typing import Any

from .decisioning import ACTION_REGISTRY
from .growth_store import GrowthConflict, GrowthMissing, GrowthStore

UTC = timezone.utc
OBSERVATION_WINDOW = timedelta(days=7)
MIN_MATURED_PER_ARM = 20
CONTROL_FLOOR = 0.35
CONTRAST_MIN_UNITS = 40
CONTRAST_MIN_ARM = 10
CONTRAST_MIN_PROPENSITY = 0.05
FEATURE_STRATA = frozenset({"all", "no_purchase_90d", "single_purchase_90d", "repeat_purchase_90d"})


def _hash_fraction(value: str) -> float:
    return int.from_bytes(sha256(value.encode()).digest()[:8], "big") / 2**64


def _normalize(weights: dict[str, float]) -> dict[str, float]:
    total = sum(weights.values())
    return {key: value / total for key, value in weights.items()}


class ContextualPersonalizer:
    def __init__(self, store: GrowthStore, scope: str):
        self.store = store
        self.scope = scope

    def _empirical_rates(self, tx: Any, cohort: str, actions: list[str],
                         synthetic: bool, at: datetime) -> dict[str, dict[str, Any]]:
        records = [row for row in tx.all("personalization_exposures")
                   if row.get("cohort") == cohort
                   and row.get("synthetic", False) == synthetic
                   and datetime.fromisoformat(row["occurred_at"]) + OBSERVATION_WINDOW <= at
                   and row.get("action_id") in actions]
        events: dict[str, list[datetime]] = {}
        for event in tx.all("events"):
            if event.get("name") == "purchase" and event.get("synthetic", False) == synthetic:
                events.setdefault(event["customer_id"], []).append(
                    datetime.fromisoformat(event["occurred_at"])
                )
        stats: dict[str, dict[str, Any]] = {
            action: {"matured": 0, "converted": 0, "posterior_mean": None}
            for action in actions
        }
        # A customer may see multiple messages. Do not count one eventual
        # purchase repeatedly as independent evidence across several arms.
        seen_customers: set[str] = set()
        for row in sorted(records, key=lambda item: item["occurred_at"]):
            if row["customer_id"] in seen_customers:
                continue
            seen_customers.add(row["customer_id"])
            record = stats[row["action_id"]]
            record["matured"] += 1
            started = datetime.fromisoformat(row["occurred_at"])
            end = started + OBSERVATION_WINDOW
            if any(started <= timestamp <= end for timestamp in
                   events.get(row["customer_id"], [])):
                record["converted"] += 1
        for record in stats.values():
            n = record["matured"]
            # Explicitly a descriptive smoothed rate, not an uplift estimate.
            record["posterior_mean"] = (record["converted"] + 1) / (n + 2) if n else None
        return stats

    def decide(self, data: dict[str, Any]) -> dict[str, Any]:
        def decide(tx: Any) -> dict[str, Any]:
            customer = tx.get("customers", data["customer_id"])
            if customer is None:
                raise GrowthMissing("customer not found")
            key = data["request_id"]
            fingerprint = sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
            previous = tx.get("personalizations", key)
            if previous is not None:
                if not customer["consent"]:
                    raise GrowthConflict("customer consent withdrawn since decision")
                if previous["request_fingerprint"] != fingerprint:
                    raise GrowthConflict("personalization idempotency key reused")
                return previous

            candidates = sorted(set(data["candidate_action_ids"]) | {"NO_TREATMENT"})
            eligible = [
                action for action in candidates
                if action in ACTION_REGISTRY
                and ACTION_REGISTRY[action].cost <= data["budget_remaining"]
            ]
            if not data["consent_state"] or not customer["consent"] or data["frequency_remaining"] <= 0:
                eligible = ["NO_TREATMENT"]
            if "NO_TREATMENT" not in eligible:
                eligible.insert(0, "NO_TREATMENT")
            cohort = str(customer.get("attributes", {}).get("lifecycle", "unknown"))[:60]
            synthetic = bool(customer.get("synthetic", False))
            now = datetime.now(UTC)
            # Freeze a small predecision feature stratum; never recompute from
            # later outcomes during subgroup evaluation.
            from .growth_ops import _feature_snapshot
            snapshot = _feature_snapshot(customer, tx.for_customer("events", customer["customer_id"]), now)
            frequency = snapshot["value_features"]["purchase_events_90d"]
            feature_context = {
                "version": snapshot["feature_version"], "as_of": snapshot["as_of"],
                "purchase_stratum": ("no_purchase_90d" if frequency == 0 else
                                     "single_purchase_90d" if frequency == 1 else "repeat_purchase_90d"),
            }
            observed = self._empirical_rates(tx, cohort, eligible, synthetic, now)
            treatment = [action for action in eligible if action != "NO_TREATMENT"]
            ready = bool(treatment) and all(
                observed[action]["matured"] >= MIN_MATURED_PER_ARM for action in eligible
            )
            if not treatment:
                distribution = {"NO_TREATMENT": 1.0}
            elif ready:
                scores = {
                    action: max(0.01, observed[action]["posterior_mean"])
                    for action in treatment
                }
                treatment_weights = _normalize(scores)
                distribution = {"NO_TREATMENT": CONTROL_FLOOR}
                distribution.update({
                    action: (1 - CONTROL_FLOOR) * treatment_weights[action]
                    for action in treatment
                })
            else:
                distribution = {"NO_TREATMENT": CONTROL_FLOOR}
                distribution.update({
                    action: (1 - CONTROL_FLOOR) / len(treatment)
                    for action in treatment
                })

            draw = _hash_fraction(
                json.dumps([self.scope, data["request_id"]], separators=(",", ":"))
            )
            running = 0.0
            chosen = next(reversed(distribution))
            for action, probability in distribution.items():
                running += probability
                if draw < running:
                    chosen = action
                    break
            decision = {
                "decision_id": "pd_" + sha256((self.scope + ":" + key).encode()).hexdigest()[:22],
                "customer_id": data["customer_id"],
                "request_id": key, "request_fingerprint": fingerprint,
                "placement": data["placement"], "cohort": cohort,
                "feature_context": feature_context,
                "eligible_action_ids": eligible,
                "constraint_snapshot": {"consent": bool(data["consent_state"] and customer["consent"]),
                                        "budget_remaining": data["budget_remaining"],
                                        "frequency_remaining": data["frequency_remaining"]},
                "action_id": chosen, "action_distribution": distribution,
                "propensity": distribution[chosen],
                "policy_id": "contextual_observational_policy",
                "learning_status": "matured" if ready else "collecting_evidence",
                "matured_sample_counts": {key: v["matured"] for key, v in observed.items()},
                "evidence_tier": "D", "causal_claim": False,
                "exposure_confirmed": False, "synthetic": synthetic,
                "created_at": now.isoformat(),
                "note": "Decision is not exposure. Confirm actual display separately.",
            }
            tx.put("personalizations", key, decision, new=True)
            return decision
        return self.store.run(self.scope, decide, write=True)

    def confirm_exposure(self, request_id: str, surface: str) -> dict[str, Any]:
        def confirm(tx: Any) -> dict[str, Any]:
            decision = tx.get("personalizations", request_id)
            if decision is None:
                raise GrowthMissing("personalization not found")
            if surface != decision["placement"]:
                raise GrowthConflict("exposure surface must match the decision")
            key = request_id
            existing = tx.get("personalization_exposures", key)
            if existing is not None:
                return existing
            if datetime.now(UTC) - datetime.fromisoformat(decision["created_at"]) > timedelta(minutes=15):
                raise GrowthConflict("personalization decision expired; request a fresh decision")
            customer = tx.get("customers", decision["customer_id"])
            if customer is None or not customer["consent"]:
                raise GrowthConflict("customer no longer consents")
            exposure = {
                "decision_id": decision["decision_id"], "request_id": request_id,
                "customer_id": decision["customer_id"], "cohort": decision["cohort"],
                "action_id": decision["action_id"], "surface": surface,
                "occurred_at": datetime.now(UTC).isoformat(),
                "synthetic": decision["synthetic"],
            }
            tx.put("personalization_exposures", key, exposure, new=True)
            decision["exposure_confirmed"] = True
            tx.put("personalizations", request_id, decision)
            return exposure
        return self.store.run(self.scope, confirm, write=True)

    def offline_evidence(self, target_action_id: str, *, synthetic: bool = False) -> dict[str, Any]:
        """Read-only IPS diagnostic from confirmed, matured logged decisions.

        Reuses the repository's existing OPE estimator. No policy model is
        trained, no missing propensities are invented, and no promotion occurs.
        The earliest confirmed exposure per customer is the analysis unit.
        """
        from growthevo.rl.ope import LoggedBanditRecord, evaluate_policy

        if target_action_id not in ACTION_REGISTRY:
            raise GrowthConflict("target action is not in the registry")

        def evaluate(tx: Any) -> dict[str, Any]:
            now = datetime.now(UTC)
            decisions = {d["request_id"]: d for d in tx.all("personalizations")}
            purchases: dict[str, list[datetime]] = {}
            for event in tx.all("events"):
                if event["name"] != "purchase" or bool(event.get("synthetic")) != synthetic:
                    continue
                purchases.setdefault(event["customer_id"], []).append(
                    datetime.fromisoformat(event["occurred_at"])
                )

            exposures = sorted(
                (row for row in tx.all("personalization_exposures")
                 if bool(row.get("synthetic")) == synthetic),
                key=lambda row: (row["occurred_at"], row["request_id"]),
            )
            seen: set[str] = set()
            records = []
            unsupported = 0
            excluded_immature = 0
            realized_target = 0
            for exposure in exposures:
                customer_id = exposure["customer_id"]
                if customer_id in seen:
                    continue
                seen.add(customer_id)
                decision = decisions.get(exposure["request_id"])
                if (decision is None or decision["decision_id"] != exposure["decision_id"]
                        or decision["action_id"] != exposure["action_id"]
                        or decision["customer_id"] != customer_id):
                    raise GrowthConflict("exposure and logged policy evidence disagree")
                start = datetime.fromisoformat(exposure["occurred_at"])
                end = start + OBSERVATION_WINDOW
                if end > now:
                    excluded_immature += 1
                    continue
                distribution = decision["action_distribution"]
                probability = distribution.get(target_action_id, 0.0)
                if not 0 < probability <= 1:
                    unsupported += 1
                    continue
                propensity = decision["propensity"]
                if not 0 < propensity <= 1 or propensity != distribution[exposure["action_id"]]:
                    raise GrowthConflict("logged behavior probability is inconsistent")
                converted = any(
                    start <= timestamp <= end
                    for timestamp in purchases.get(customer_id, ())
                )
                if exposure["action_id"] == target_action_id:
                    realized_target += 1
                records.append(LoggedBanditRecord(
                    reward=float(converted),
                    behavior_propensity=propensity,
                    target_action_probability=float(
                        exposure["action_id"] == target_action_id
                    ),
                    baseline_q=0.0, target_q=0.0,
                    record_id=decision["decision_id"],
                ))

            result: dict[str, Any] = {
                "target_action_id": target_action_id,
                "source": "synthetic" if synthetic else "observed",
                "matured_units": len(records),
                "observed_target_units": realized_target,
                "immature_units": excluded_immature,
                "unsupported_units": unsupported,
                "causal_claim": False,
                "promotion_allowed": False,
                "method": "inverse_propensity_scoring",
                "note": "Diagnostic IPS only. Requires verified assignment, positivity, outcome contracts and independent review.",
            }
            # If ANY mature decision had no target support, using the supported
            # subset would bias an evaluation of the full customer population.
            if unsupported:
                return dict(result, status="unsupported_target_policy", estimate=None)
            if len(records) < 40 or realized_target < 10:
                return dict(result, status="insufficient_evidence", estimate=None)

            estimate = evaluate_policy(records)
            return dict(result, status="diagnostic_only", estimate={
                "ips_conversion_rate": estimate.ips,
                "ips_standard_error": estimate.ips_standard_error,
                "effective_sample_size": estimate.effective_sample_size,
                "effective_sample_ratio": estimate.effective_sample_ratio,
                "support_coverage": estimate.support_coverage,
            })

        return self.store.run(self.scope, evaluate)

    def contrast_evidence(self, target_action_id: str, placement: str, *,
                          stratum: str = "all", synthetic: bool = False) -> dict[str, Any]:
        """Paired IPS contrast versus no treatment on first confirmed exposures.

        Diagnostic only: confirmation selection, overlapping interventions and
        assignment integrity still require independent causal validation.
        """
        if target_action_id not in ACTION_REGISTRY or target_action_id == "NO_TREATMENT":
            raise GrowthConflict("contrast requires a registered treatment action")
        if stratum not in FEATURE_STRATA or not 2 <= len(placement) <= 100:
            raise ValueError("invalid contrast scope")

        def evaluate(tx: Any) -> dict[str, Any]:
            now = datetime.now(UTC)
            decisions = {d["request_id"]: d for d in tx.all("personalizations")}
            purchases: dict[str, list[datetime]] = {}
            for event in tx.all("events"):
                if event["name"] == "purchase" and bool(event.get("synthetic")) == synthetic:
                    purchases.setdefault(event["customer_id"], []).append(datetime.fromisoformat(event["occurred_at"]))
            exposures = sorted(
                (row for row in tx.all("personalization_exposures")
                 if bool(row.get("synthetic")) == synthetic),
                key=lambda row: (datetime.fromisoformat(row["occurred_at"]), row["request_id"]),
            )
            seen: set[str] = set()
            target_weights, control_weights, differences = [], [], []
            target_terms, control_terms = [], []
            immature = unsupported = weak_overlap = missing_context = 0
            for exposure in exposures:
                decision = decisions.get(exposure["request_id"])
                if (decision is None or decision["decision_id"] != exposure["decision_id"]
                        or decision["customer_id"] != exposure["customer_id"]
                        or decision["action_id"] != exposure["action_id"]
                        or bool(decision.get("synthetic")) != synthetic
                        or decision.get("placement") != exposure.get("surface")):
                    raise GrowthConflict("exposure and logged policy evidence disagree")
                if decision["placement"] != placement:
                    continue
                customer_id = exposure["customer_id"]
                if customer_id in seen:
                    continue
                seen.add(customer_id)
                start = datetime.fromisoformat(exposure["occurred_at"])
                created = datetime.fromisoformat(decision["created_at"])
                if not created <= start <= created + timedelta(minutes=15):
                    raise GrowthConflict("invalid decision-to-exposure chronology")
                if start + OBSERVATION_WINDOW > now:
                    immature += 1
                    continue
                if stratum != "all":
                    context = decision.get("feature_context")
                    if (not isinstance(context, dict) or context.get("version") != "observed-v1"
                            or context.get("purchase_stratum") not in FEATURE_STRATA - {"all"}
                            or not context.get("as_of")):
                        missing_context += 1
                        continue
                    if datetime.fromisoformat(context["as_of"]) > created:
                        raise GrowthConflict("feature context postdates decision")
                    if context["purchase_stratum"] != stratum:
                        continue
                distribution = decision["action_distribution"]
                action = decision["action_id"]
                propensity = decision["propensity"]
                if (not isinstance(distribution, dict) or not distribution
                        or any(a not in ACTION_REGISTRY or type(p) not in (int, float)
                               or not isfinite(p) or not 0 <= p <= 1 for a, p in distribution.items())
                        or abs(fsum(distribution.values()) - 1) > 1e-9
                        or type(propensity) not in (int, float) or not 0 < propensity <= 1
                        or propensity != distribution.get(action)):
                    raise GrowthConflict("invalid logged action distribution")
                p_t = distribution.get(target_action_id, 0)
                p_c = distribution.get("NO_TREATMENT", 0)
                if min(p_t, p_c) <= 0:
                    unsupported += 1
                    continue
                if min(p_t, p_c) < CONTRAST_MIN_PROPENSITY:
                    weak_overlap += 1
                    continue
                reward = float(any(start <= at <= start + OBSERVATION_WINDOW
                                   for at in purchases.get(customer_id, ())))
                w_t = 1 / p_t if action == target_action_id else 0.0
                w_c = 1 / p_c if action == "NO_TREATMENT" else 0.0
                target_weights.append(w_t)
                control_weights.append(w_c)
                target_terms.append(w_t * reward)
                control_terms.append(w_c * reward)
                differences.append((w_t - w_c) * reward)
            n = len(differences)
            def ess(weights: list[float]) -> float:
                denominator = fsum(w*w for w in weights)
                return fsum(weights)**2 / denominator if denominator else 0.0
            target_ess, control_ess = ess(target_weights), ess(control_weights)
            target_n = sum(w > 0 for w in target_weights)
            control_n = sum(w > 0 for w in control_weights)
            result = {
                "target_action_id": target_action_id, "control_action_id": "NO_TREATMENT",
                "placement": placement, "stratum": stratum,
                "source": "synthetic" if synthetic else "observed", "as_of": now.isoformat(),
                "method": "paired_ips_contrast", "observation_window_days": 7,
                "matured_supported_units": n, "target_units": target_n, "control_units": control_n,
                "target_ess": target_ess, "control_ess": control_ess,
                "immature_units": immature, "unsupported_units": unsupported,
                "weak_overlap_units": weak_overlap, "missing_feature_context_units": missing_context,
                "causal_claim": False, "promotion_allowed": False,
                "note": "Confirmed-exposure diagnostic; not an audited causal or individual uplift estimate.",
            }
            if unsupported or weak_overlap:
                return dict(result, status="insufficient_overlap", estimate=None)
            if n < CONTRAST_MIN_UNITS or min(target_n, control_n, target_ess, control_ess) < CONTRAST_MIN_ARM:
                return dict(result, status="insufficient_evidence", estimate=None)
            delta = fsum(differences) / n
            se = sqrt(fsum((term - delta)**2 for term in differences) / (n - 1) / n)
            # Unclipped normal approximation: IPS terms are not bounded by one.
            return dict(result, status="diagnostic_only", estimate={
                "target_ips_rate": fsum(target_terms) / n, "control_ips_rate": fsum(control_terms) / n,
                "difference_pp": 100 * delta, "standard_error_pp": 100 * se,
                "approximate_95_interval_pp": [100 * (delta - 1.96 * se), 100 * (delta + 1.96 * se)],
            })

        return self.store.run(self.scope, evaluate)

    def metrics(self) -> dict[str, Any]:
        def collect(tx: Any) -> dict[str, Any]:
            decisions = tx.all("personalizations")
            exposures = tx.all("personalization_exposures")
            return {
                "decisions": len(decisions), "confirmed_exposures": len(exposures),
                "recent_decisions": decisions[-20:],
                "evidence_tier": "D", "causal_claim": False,
                "metric_definition": "Matured observed purchase rate by customer cohort and action.",
                "policy": "Bounded treatment allocation with a control floor.",
            }
        return self.store.run(self.scope, collect)
