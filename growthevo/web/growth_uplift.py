"""Offline, decision-level shadow uplift validation using the existing DR learner.

An exact binary candidate policy defines the evaluation population. The Channel
enum is used only as the learner's internal binary treatment label: it does not
infer a delivery channel or pool distinct marketing action IDs.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from math import fsum, isfinite, sqrt
from typing import Any

from growthevo.causal import CrossFittedDRLearner, LoggedTreatmentRecord
from growthevo.models import Channel

from .decisioning import ACTION_REGISTRY
from .growth_store import GrowthConflict, GrowthStore

VERSION = "binary-dr-shadow-v1"
WINDOW = timedelta(days=7)
STRATA = ("no_purchase_90d", "single_purchase_90d", "repeat_purchase_90d")
CONTROL = "NO_TREATMENT"
TREATMENT_LABEL = Channel.IN_APP
FLOOR = 0.05


def _features(stratum: str) -> tuple[float, float]:
    return (float(stratum == STRATA[1]), float(stratum == STRATA[2]))


def collect_binary_rows(tx: Any, target_action_id: str, placement: str, synthetic: bool,
                        now: datetime, *, enrollment_start: datetime | None = None,
                        enrollment_end: datetime | None = None) -> tuple[list[tuple[datetime, str, LoggedTreatmentRecord]], Counter]:
    """Same decision-level label contract for training and prospective comparison."""
    pair = {CONTROL, target_action_id}
    purchases: dict[str, list[tuple[datetime, datetime | None]]] = {}
    for event in tx.all("events"):
        if event["name"] == "purchase" and bool(event.get("synthetic")) == synthetic:
            purchases.setdefault(event["customer_id"], []).append(
                (datetime.fromisoformat(event["occurred_at"]),
                 datetime.fromisoformat(event["ingested_at"]) if event.get("ingested_at") else None))
    decisions = sorted(
        (row for row in tx.all("personalizations")
         if row.get("placement") == placement and bool(row.get("synthetic")) == synthetic),
        key=lambda row: (datetime.fromisoformat(row["created_at"]), row["request_id"]),
    )
    seen: set[str] = set()
    rows: list[tuple[datetime, str, LoggedTreatmentRecord]] = []
    excluded = Counter()
    for row in decisions:
        customer = row["customer_id"]
        if customer in seen:
            excluded["repeat_decision"] += 1
            continue
        seen.add(customer)
        at = datetime.fromisoformat(row["created_at"])
        if enrollment_start is not None and at < enrollment_start:
            excluded["prior_customer"] += 1
            continue
        if enrollment_end is not None and at >= enrollment_end:
            continue
        if at + WINDOW > now:
            excluded["immature"] += 1
            continue
        distribution = row["action_distribution"]
        action = row["action_id"]
        if (not isinstance(distribution, dict) or not distribution
                or any(a not in ACTION_REGISTRY or type(p) not in (float, int)
                       or not isfinite(p) or not 0 <= p <= 1
                       for a, p in distribution.items())
                or abs(fsum(distribution.values()) - 1) > 1e-9
                or type(row["propensity"]) not in (float, int)
                or row["propensity"] <= 0 or row["propensity"] != distribution.get(action)):
            raise GrowthConflict("invalid logged action distribution")
        # Do not select only the realized treatment/control arms from a
        # multi-arm policy; the population is defined by candidate support.
        if {a for a, p in distribution.items() if p > 0} != pair:
            excluded["not_exact_binary_policy"] += 1
            continue
        context = row.get("feature_context")
        if (not isinstance(context, dict) or context.get("version") != "observed-v1"
                or context.get("purchase_stratum") not in STRATA or not context.get("as_of")):
            excluded["missing_feature_context"] += 1
            continue
        if datetime.fromisoformat(context["as_of"]) > at:
            raise GrowthConflict("feature context postdates decision")
        if min(distribution[CONTROL], distribution[target_action_id]) < FLOOR:
            excluded["weak_overlap"] += 1
            continue
        stratum = context["purchase_stratum"]
        # Decision-level outcome, including unconfirmed exposure, avoids
        # selecting on display. No assumption that a decision was delivered.
        in_window = [ingested for event_at, ingested in purchases.get(customer, ())
                     if at < event_at <= at + WINDOW]
        if any(ingested is None for ingested in in_window):
            excluded["missing_outcome_ingestion_time"] += 1
            continue
        # Labels use only events known by the end of their window,
        # preventing late backfill from leaking into a historical fit.
        if any(ingested > at + WINDOW for ingested in in_window):
            excluded["late_outcome_events"] += 1
        reward = float(any(ingested <= at + WINDOW for ingested in in_window))
        record = LoggedTreatmentRecord(
            unit_id=row["decision_id"], group_id=customer,
            features=_features(stratum),
            action=TREATMENT_LABEL if action == target_action_id else Channel.NO_TREATMENT,
            outcome=reward, action_propensities={
                TREATMENT_LABEL: distribution[target_action_id],
                Channel.NO_TREATMENT: distribution[CONTROL],
            },
        )
        rows.append((at, stratum, record))

    return rows, excluded


class ShadowUpliftEvaluator:
    def __init__(self, store: GrowthStore, scope: str):
        self.store = store
        self.scope = scope

    def evaluate(self, target_action_id: str, placement: str, *,
                 synthetic: bool = False, transaction: Any = None) -> dict[str, Any]:
        if target_action_id not in ACTION_REGISTRY or target_action_id == CONTROL:
            raise GrowthConflict("shadow model requires a registered treatment")
        if not 2 <= len(placement) <= 100:
            raise ValueError("invalid placement")

        def inspect(tx: Any) -> dict[str, Any]:
            now = datetime.now(timezone.utc)
            rows, excluded = collect_binary_rows(tx, target_action_id, placement, synthetic, now)

            base = {"model_version": VERSION, "feature_version": "observed-v1",
                    "source": "synthetic" if synthetic else "observed",
                    "target_action_id": target_action_id, "placement": placement,
                    "as_of": now.isoformat(), "eligible_units": len(rows),
                    "excluded": dict(excluded), "training_units": 0, "holdout_units": 0,
                    "embargo_units": 0, "estimate": None, "strata": [],
                    "causal_claim": False, "promotion_allowed": False,
                    "minimum_predicted_effect": FLOOR,
                    "note": "Decision-level shadow validation; no online model deployment or causal claim."}
            if excluded["missing_outcome_ingestion_time"]:
                return dict(base, status="missing_outcome_provenance")
            if excluded["weak_overlap"]:
                return dict(base, status="insufficient_overlap")
            if len(rows) < 120:
                return dict(base, status="insufficient_evidence")
            # Fixed 70/30 chronological split; all tied timestamps go to holdout.
            # Training outcomes must mature strictly before the first holdout decision.
            cutoff = rows[len(rows) * 7 // 10][0]
            train = [item for item in rows if item[0] + WINDOW < cutoff]
            held = [item for item in rows if item[0] >= cutoff]
            base.update(training_units=len(train), holdout_units=len(held),
                        embargo_units=len(rows) - len(train) - len(held),
                        holdout_start=cutoff.isoformat())
            def arm_counts(items: list[tuple[datetime, str, LoggedTreatmentRecord]]) -> Counter:
                return Counter(item[2].action for item in items)
            train_counts, held_counts = arm_counts(train), arm_counts(held)
            arms = (TREATMENT_LABEL, Channel.NO_TREATMENT)
            if (len(train) < 80 or len(held) < 40
                    or min(train_counts[a] for a in arms) < 20
                    or min(held_counts[a] for a in arms) < 10):
                return dict(base, status="insufficient_evidence")
            model = CrossFittedDRLearner(n_folds=5, practical_overlap_floor=FLOOR).fit(
                (item[2] for item in train), treatment=TREATMENT_LABEL)
            stratum_counts = Counter((s, r.action) for _, s, r in train)
            choices = {}
            for stratum in STRATA:
                supported = min(stratum_counts[stratum, a] for a in arms) >= 10
                prediction = model.predict(_features(stratum)) if supported else None
                supported = bool(prediction and prediction.support_score >= .9
                                 and -1 <= prediction.effect <= 1)
                chosen = (TREATMENT_LABEL if supported and prediction.effect > FLOOR
                          else Channel.NO_TREATMENT)
                choices[stratum] = chosen
                base["strata"].append({
                    "stratum": stratum, "support_eligible": supported,
                    "training_treatment_units": stratum_counts[stratum, TREATMENT_LABEL],
                    "training_control_units": stratum_counts[stratum, Channel.NO_TREATMENT],
                    "predicted_difference_pp": 100 * prediction.effect if supported else None,
                    "residual_uncertainty": prediction.uncertainty if supported else None,
                    "shadow_action_id": target_action_id if chosen is TREATMENT_LABEL else CONTROL,
                })
            if not any(item["support_eligible"] for item in base["strata"]):
                return dict(base, status="insufficient_feature_support")

            policy_terms, control_terms, policy_weights, control_weights = [], [], [], []
            for _, stratum, row in held:
                chosen = choices[stratum]
                w = float(row.action is chosen) / row.action_propensities[chosen]
                w0 = float(row.action is Channel.NO_TREATMENT) / row.action_propensities[Channel.NO_TREATMENT]
                policy_weights.append(w)
                control_weights.append(w0)
                policy_terms.append(w * row.outcome)
                control_terms.append(w0 * row.outcome)

            def ess(weights: list[float]) -> float:
                total = fsum(w*w for w in weights)
                return fsum(weights)**2 / total if total else 0.0

            base.update(policy_ess=ess(policy_weights), control_ess=ess(control_weights))
            if min(base["policy_ess"], base["control_ess"]) < 10:
                return dict(base, status="insufficient_holdout_support")
            differences = [p - c for p, c in zip(policy_terms, control_terms, strict=True)]
            n = len(held)
            delta = fsum(differences) / n
            se = sqrt(fsum((term - delta)**2 for term in differences) / (n - 1) / n)
            # Report fingerprint commits to the analysis records and split, but
            # does not export any raw customer or decision identifiers.
            digest_rows = [(at.isoformat(), s, r.unit_id, r.group_id, r.action.value, r.outcome,
                            sorted((a.value, p) for a, p in r.action_propensities.items()))
                           for at, s, r in rows]
            base["evaluation_fingerprint"] = sha256(json.dumps(
                [VERSION, self.scope, target_action_id, placement, synthetic, cutoff.isoformat(), digest_rows],
                sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            return dict(base, status="shadow_diagnostic_only", estimate={
                "policy_ips_rate": fsum(policy_terms) / n,
                "control_ips_rate": fsum(control_terms) / n,
                "difference_pp": 100 * delta, "standard_error_pp": 100 * se,
                "approximate_95_interval_pp": [100 * (delta - 1.96 * se), 100 * (delta + 1.96 * se)],
                "shadow_treatment_fraction": sum(choices[s] is TREATMENT_LABEL for _, s, _ in held) / n,
            })

        return inspect(transaction) if transaction is not None else self.store.run(self.scope, inspect)
