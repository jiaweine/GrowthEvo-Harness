"""Growth domain operations: CDP, events, journeys, experimental exposure and feedback.

The unit of authority is the authenticated principal scope. All multi-record
mutations use the existing PostgreSQL transaction, never process-local caches.
Channel actions create *intent* records; they do not claim external delivery.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, localcontext
from hashlib import sha256
import json
import re
from typing import Any

from .growth_store import GrowthConflict, GrowthMissing, GrowthStore
from .growth_statistics import sample_ratio_diagnostics, wilson_95

UTC = timezone.utc


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def _require(tx: Any, kind: str, key: str) -> dict[str, Any]:
    value = tx.get(kind, key)
    if value is None:
        raise GrowthMissing(f"{kind} not found")
    return value


def _customer_revision(customer: dict[str, Any]) -> str:
    return sha256(json.dumps(customer, sort_keys=True, separators=(",", ":"),
                             ensure_ascii=False).encode("utf-8")).hexdigest()


def _observed_events(customer: dict[str, Any], events: list[dict[str, Any]],
                     now: datetime) -> list[tuple[datetime, str]]:
    return [(at, e["name"]) for e in events
            if bool(e.get("synthetic")) == bool(customer.get("synthetic"))
            and (at := datetime.fromisoformat(e["occurred_at"])) <= now]


def _value_features(customer: dict[str, Any], events: list[dict[str, Any]],
                    now: datetime) -> dict[str, Any]:
    """Descriptive RFM signals from recorded purchase events, not a revenue ledger."""
    purchases = [(at, e) for e in events if e["name"] == "purchase"
                 and bool(e.get("synthetic")) == bool(customer.get("synthetic"))
                 and (at := datetime.fromisoformat(e["occurred_at"])) <= now]
    latest = max((at for at, _ in purchases), default=None)
    recent = [e for at, e in purchases if at >= now - timedelta(days=90)]
    amounts: dict[str, Decimal] = {}
    valid = 0
    # Only explicit nonnegative numeric amounts and explicit uppercase currency
    # codes count. Do not guess currency or silently treat missing as zero.
    with localcontext() as ctx:
        ctx.prec = 40
        for event in recent:
            properties = event.get("properties") or {}
            raw, currency = properties.get("amount"), properties.get("currency")
            if type(raw) not in (int, float) or not isinstance(currency, str):
                continue
            if re.fullmatch(r"[A-Z]{3}", currency) is None:
                continue
            try:
                amount = Decimal(str(raw))
            except (InvalidOperation, ValueError):
                continue
            if not amount.is_finite() or not 0 <= amount <= Decimal("1000000000000"):
                continue
            # Bound input precision, not currency-specific rounding.
            if amount.as_tuple().exponent < -6:
                continue
            amounts[currency] = amounts.get(currency, Decimal(0)) + amount
            valid += 1
    if latest is None:
        stage = "no_recorded_purchase"
    elif not recent:
        stage = "no_purchase_90d"
    elif len(recent) == 1:
        stage = "single_purchase_90d"
    else:
        stage = "repeat_purchase_90d"
    return {
        "as_of": _iso(now), "window_days": 90,
        "source": "synthetic" if customer.get("synthetic") else "observed",
        "causal_claim": False,
        "lifecycle": stage,
        "last_purchase_at": _iso(latest) if latest else None,
        "recency_days": (now - latest).days if latest else None,
        "purchase_events_90d": len(recent),
        "amount_records_90d": valid,
        "missing_amount_records_90d": len(recent) - valid,
        "amount_status": ("no_purchase" if not recent else "complete" if valid == len(recent)
                          else "partial" if valid else "unavailable"),
        "recorded_amounts_90d": [
            {"currency": currency, "amount": format(amount, "f")}
            for currency, amount in sorted(amounts.items())
        ],
    }


def _feature_snapshot(customer: dict[str, Any], events: list[dict[str, Any]],
                      now: datetime) -> dict[str, Any]:
    # These features describe recorded behavior, never model predictions.
    observed = _observed_events(customer, events, now)
    last = max((at for at, _ in observed), default=None)
    recent = [(at, name) for at, name in observed if at >= now - timedelta(days=30)]
    features = {
        "as_of": _iso(now),
        "source": "synthetic" if customer.get("synthetic") else "observed",
        "causal_claim": False,
        "last_event_at": _iso(last) if last else None,
        "events_7d": sum(at >= now - timedelta(days=7) for at, _ in recent),
        "events_30d": len(recent),
        "purchase_events_30d": sum(name == "purchase" for _, name in recent),
    }
    # UTC calendar buckets, including the partial current day; zero means no recorded event.
    today = now.astimezone(UTC).date()
    days = [(today - timedelta(days=offset)).isoformat() for offset in range(13, -1, -1)]
    daily = {day: {"date": day, "events": 0, "purchases": 0} for day in days}
    for at, name in observed:
        bucket = daily.get(at.astimezone(UTC).date().isoformat())
        if bucket is not None:
            bucket["events"] += 1
            bucket["purchases"] += int(name == "purchase")
    tags = []
    if last is None:
        tags.append("no_recorded_activity")
    elif last >= now - timedelta(days=7):
        tags.append("active_7d")
    elif last < now - timedelta(days=30):
        tags.append("inactive_30d")
    if features["purchase_events_30d"]:
        tags.append("purchased_30d")
    return {
        "feature_version": "observed-v1",
        "customer_id": customer["customer_id"],
        "as_of": _iso(now),
        "source": features["source"],
        "behavior_features": features,
        "behavior_tags": tags,
        "activity_series": list(daily.values()),
        "value_features": _value_features(customer, events, now),
    }


def _identity_key(scope: str, namespace: str, external_id: str) -> str:
    return sha256(json.dumps([scope, namespace, external_id], separators=(",", ":"),
                             ensure_ascii=False).encode("utf-8")).hexdigest()


def _matches(tx: Any, customer: dict[str, Any], segment: dict[str, Any], *,
             now: datetime | None = None,
             events: list[dict[str, Any]] | None = None) -> bool:
    if not all(customer["attributes"].get(k) == v for k, v in segment["equals"].items()):
        return False
    rule = segment.get("behavior")
    value_rule = segment.get("value_rule")
    if rule is None and value_rule is None:
        return True
    now = now or _now()
    if events is None:
        events = tx.for_customer("events", customer["customer_id"])
    if rule is not None:
        since = now - timedelta(days=rule["window_days"])
        count = sum(at >= since and name == rule["event_name"]
                    for at, name in _observed_events(customer, events, now))
        matches = count >= rule["count"] if rule["operator"] == "at_least" else count <= rule["count"]
        if not matches:
            return False
    if value_rule is None:
        return True
    value = _value_features(customer, events, now)
    metric = value_rule["metric"]
    if metric == "recorded_amount_90d":
        # Missing data cannot establish a monetary threshold, even for at_most.
        if value["amount_status"] != "complete":
            return False
        amount = next((row["amount"] for row in value["recorded_amounts_90d"]
                       if row["currency"] == value_rule["currency"]), None)
        actual = Decimal(amount) if amount is not None else None
    else:
        actual = value[metric]
    if actual is None:
        return False
    threshold = Decimal(str(value_rule["threshold"]))
    return actual >= threshold if value_rule["operator"] == "at_least" else actual <= threshold


def _journey_block_reason(tx: Any, customer: dict[str, Any],
                          journey: dict[str, Any]) -> str | None:
    """One eligibility contract for enrollment, scheduling and dispatch."""
    if not journey["active"]:
        return "journey is stopped"
    if not customer["consent"]:
        return "customer withdrew consent"
    if bool(customer.get("synthetic")) != bool(journey.get("synthetic")):
        return "customer and journey have different data origins"
    segment_id = journey["segment_id"]
    if segment_id and not _matches(tx, customer, _require(tx, "segments", segment_id)):
        return "customer no longer matches journey segment"
    return None


class GrowthOperations:
    def __init__(self, store: GrowthStore, scope: str):
        self.store = store
        self.scope = scope

    def _read(self, fn: Any) -> Any:
        return self.store.run(self.scope, fn)

    def _write(self, fn: Any) -> Any:
        return self.store.run(self.scope, fn, write=True)

    def list(self, kind: str) -> list[dict[str, Any]]:
        if kind not in {"customers", "events", "segments", "offers", "creatives",
                        "journeys", "jobs", "deliveries", "experiments", "exposures"}:
            raise ValueError("unsupported collection")
        return self._read(lambda tx: tx.all(kind))

    def customer_directory(self, *, query: str = "", origin: str = "all",
                           consent: bool | None = None, offset: int = 0,
                           limit: int = 12) -> dict[str, Any]:
        return self._read(lambda tx: tx.customer_directory(
            query=query, origin=origin, consent=consent, offset=offset, limit=limit,
        ))

    def create(self, kind: str, key: str, data: dict[str, Any]) -> dict[str, Any]:
        if kind not in {"customers", "segments", "offers", "creatives"}:
            raise ValueError("unsupported resource")
        document = dict(data, created_at=_iso(_now()), synthetic=False)

        def insert(tx: Any) -> dict[str, Any]:
            tx.put(kind, key, document, new=True)
            return document
        return self._write(insert)

    def update_customer(self, customer_id: str, change: dict[str, Any]) -> dict[str, Any]:
        def update(tx: Any) -> dict[str, Any]:
            customer = _require(tx, "customers", customer_id)
            expected = change.get("expected_revision")
            if expected is not None and expected != _customer_revision(customer):
                raise GrowthConflict("customer changed since it was read; refresh before editing")
            if change.get("attributes") is not None:
                customer["attributes"].update(change["attributes"])
                if len(customer["attributes"]) > 32:
                    raise GrowthConflict("customer attribute limit exceeded")
            if change.get("consent") is not None:
                customer["consent"] = change["consent"]
            customer["updated_at"] = _iso(_now())
            tx.put("customers", customer_id, customer)
            return customer
        return self._write(update)

    def audience_insights(self, segment_id: str | None, origin: str) -> dict[str, Any]:
        """Bounded aggregate-only analysis for the model-facing tool boundary."""
        if origin not in {"observed", "synthetic"}:
            raise ValueError("invalid data origin")

        def inspect(tx: Any) -> dict[str, Any]:
            now = _now()
            segment = _require(tx, "segments", segment_id) if segment_id else None
            cohort = []
            for customer in tx.all("customers"):
                if bool(customer.get("synthetic")) != (origin == "synthetic"):
                    continue
                events = tx.for_customer("events", customer["customer_id"])
                if segment is None or _matches(tx, customer, segment, now=now, events=events):
                    cohort.append((customer, events))
            base = {"feature_version": "observed-v1", "source": origin,
                    "as_of": _iso(now), "causal_claim": False,
                    "minimum_cohort": 10, "minimum_subgroup": 5}
            total = len(cohort)
            if total < 10:
                return dict(base, status="insufficient_cohort", metrics=None)
            counts = {"authorized": 0, "active_7d": 0, "purchase_90d": 0,
                      "repeat_purchase_90d": 0, "complete_purchase_amount_90d": 0}
            for customer, events in cohort:
                snapshot = _feature_snapshot(customer, events, now)
                value = snapshot["value_features"]
                counts["authorized"] += bool(customer.get("consent"))
                counts["active_7d"] += snapshot["behavior_features"]["events_7d"] > 0
                counts["purchase_90d"] += value["purchase_events_90d"] > 0
                counts["repeat_purchase_90d"] += value["purchase_events_90d"] >= 2
                counts["complete_purchase_amount_90d"] += value["amount_status"] == "complete"
            # Coarse bands and complement suppression reduce small-cell leakage.
            # Not a formal differential-privacy guarantee across repeated queries.
            def band(count: int) -> list[int] | None:
                if min(count, total - count) < 5:
                    return None
                low = (count * 10 // total) * 10
                return [low, min(100, low + 10)]
            return dict(base, status="ok", cohort_size_band=[total // 10 * 10,
                        total // 10 * 10 + 9],
                        metrics={key: band(count) for key, count in counts.items()},
                        metric_unit="percent_band", suppressed_metric=None)
        return self._read(inspect)

    def feature_snapshot(self, customer_id: str) -> dict[str, Any]:
        def inspect(tx: Any) -> dict[str, Any]:
            customer = _require(tx, "customers", customer_id)
            return _feature_snapshot(customer, tx.for_customer("events", customer_id), _now())
        return self._read(inspect)

    def bind_identity(self, customer_id: str, namespace: str, external_id: str) -> dict[str, Any]:
        key = _identity_key(self.scope, namespace, external_id)

        def bind(tx: Any) -> dict[str, Any]:
            customer = _require(tx, "customers", customer_id)
            if customer.get("synthetic"):
                raise GrowthConflict("external identity cannot bind to synthetic customer")
            previous = tx.get("identities", key)
            if previous is not None:
                if previous["customer_id"] == customer_id and previous["status"] == "active":
                    return previous
                raise GrowthConflict("identity is already bound or permanently revoked")
            if len(tx.for_customer("identities", customer_id)) >= 100:
                raise GrowthConflict("customer identity history limit exceeded")
            record = {"binding_id": key, "namespace": namespace,
                      "customer_id": customer_id, "status": "active",
                      "bound_at": _iso(_now()), "source": "operator_asserted"}
            tx.put("identities", key, record, new=True)
            return record
        return self._write(bind)

    def resolve_identity(self, namespace: str, external_id: str) -> dict[str, Any]:
        key = _identity_key(self.scope, namespace, external_id)

        def resolve(tx: Any) -> dict[str, Any]:
            record = _require(tx, "identities", key)
            if record["status"] != "active":
                raise GrowthMissing("active identity not found")
            return record
        return self._read(resolve)

    def revoke_identity(self, customer_id: str, binding_id: str) -> dict[str, Any]:
        def revoke(tx: Any) -> dict[str, Any]:
            record = _require(tx, "identities", binding_id)
            if record["customer_id"] != customer_id:
                raise GrowthMissing("identity not found for customer")
            if record["status"] == "active":
                record["status"] = "revoked"
                record["revoked_at"] = _iso(_now())
                tx.put("identities", binding_id, record)
            return record
        return self._write(revoke)

    def ingest_identity_event(self, namespace: str, external_id: str,
                              data: dict[str, Any]) -> dict[str, Any]:
        key = _identity_key(self.scope, namespace, external_id)

        def ingest(tx: Any) -> dict[str, Any]:
            record = _require(tx, "identities", key)
            if record["status"] != "active":
                raise GrowthMissing("active identity not found")
            occurred = data.get("occurred_at")
            if occurred and datetime.fromisoformat(occurred) < datetime.fromisoformat(record["bound_at"]):
                raise GrowthConflict("event predates identity binding; automatic history linking is disabled")
            return self._ingest_event(tx, dict(data, customer_id=record["customer_id"],
                                               identity_binding_id=key))
        return self._write(ingest)

    def profile(self, customer_id: str) -> dict[str, Any]:
        def inspect(tx: Any) -> dict[str, Any]:
            customer = _require(tx, "customers", customer_id)
            events = tx.for_customer("events", customer_id)
            now = _now()
            return {
                "customer": customer,
                "events": events,
                **_feature_snapshot(customer, events, now),
                "identities": tx.for_customer("identities", customer_id),
                "revision": _customer_revision(customer),
                "segments": [s["segment_id"] for s in tx.all("segments") if _matches(tx, customer, s, now=now, events=events)],
                "experiments": tx.for_customer("assignments", customer_id),
                "deliveries": tx.for_customer("deliveries", customer_id),
                "jobs": tx.for_customer("jobs", customer_id),
                "exposures": tx.for_customer("exposures", customer_id),
                "decisions": tx.for_customer("personalizations", customer_id),
                "personalization_exposures": tx.for_customer("personalization_exposures", customer_id),
            }
        return self._read(inspect)

    def segment_preview(self, segment_id: str) -> dict[str, Any]:
        def preview(tx: Any) -> dict[str, Any]:
            segment = _require(tx, "segments", segment_id)
            now = _now()
            matched = [c["customer_id"] for c in tx.all("customers")
                       if _matches(tx, c, segment, now=now)]
            return {"segment_id": segment_id, "size": len(matched), "customer_ids": matched,
                    "as_of": _iso(now)}
        return self._read(preview)

    def create_experiment(self, data: dict[str, Any]) -> dict[str, Any]:
        document = dict(data, created_at=_iso(_now()), synthetic=False, state="active")
        def insert(tx: Any) -> dict[str, Any]:
            tx.put("experiments", data["experiment_id"], document, new=True)
            return document
        return self._write(insert)

    def expose(self, experiment_id: str, data: dict[str, Any]) -> dict[str, Any]:
        def assign(tx: Any) -> dict[str, Any]:
            exp = _require(tx, "experiments", experiment_id)
            if exp["state"] != "active":
                raise GrowthConflict("experiment is not active")
            customer = _require(tx, "customers", data["customer_id"])
            if not customer["consent"]:
                raise GrowthConflict("customer has no consent for experimental exposure")
            if bool(exp.get("synthetic")) != bool(customer.get("synthetic")):
                raise GrowthConflict("cannot mix synthetic and business experiment populations")
            key = experiment_id + ":" + data["request_id"]
            prior = tx.get("exposures", key)
            if prior is not None:
                if prior["customer_id"] != data["customer_id"] or prior["surface"] != data["surface"]:
                    raise GrowthConflict("exposure request identity reused for different payload")
                return prior

            assignment_key = experiment_id + ":" + data["customer_id"]
            assignment = tx.get("assignments", assignment_key)
            if assignment is None:
                identity = json.dumps([self.scope, experiment_id, data["customer_id"]], separators=(",", ":"))
                draw = int.from_bytes(sha256(identity.encode()).digest()[:8], "big") / 2**64
                running = 0.0
                variant = exp["variants"][-1]["key"]
                for candidate in exp["variants"]:
                    running += candidate["weight"] / 100
                    if draw < running:
                        variant = candidate["key"]
                        break
                assignment = {"experiment_id": experiment_id, "customer_id": data["customer_id"],
                              "variant": variant, "assigned_at": _iso(_now())}
                tx.put("assignments", assignment_key, assignment, new=True)
            exposure = {
                "exposure_id": key, "experiment_id": experiment_id,
                "customer_id": data["customer_id"], "surface": data["surface"],
                "variant": assignment["variant"], "occurred_at": _iso(_now()),
                "synthetic": customer.get("synthetic", False),
            }
            tx.put("exposures", key, exposure, new=True)
            return exposure
        return self._write(assign)

    def report(self, experiment_id: str) -> dict[str, Any]:
        def analyze(tx: Any) -> dict[str, Any]:
            exp = _require(tx, "experiments", experiment_id)
            unique: dict[str, dict[str, Any]] = {}
            for e in sorted(tx.all("exposures"), key=lambda e: e["occurred_at"]):
                if e["experiment_id"] == experiment_id:
                    unique.setdefault(e["customer_id"], e)
            events: dict[str, list[dict[str, Any]]] = {}
            for event in tx.all("events"):
                if event["name"] == exp["metric_event"]:
                    events.setdefault(event["customer_id"], []).append(event)
            now = _now()
            result = []
            matured_rates: dict[str, float | None] = {}
            for arm in exp["variants"]:
                exposed = [e for e in unique.values() if e["variant"] == arm["key"]]
                converted = 0
                matured = 0
                matured_converted = 0
                for e in exposed:
                    start = datetime.fromisoformat(e["occurred_at"])
                    end = start + timedelta(days=exp["window_days"])
                    won = any(start <= datetime.fromisoformat(event["occurred_at"]) <= end
                              for event in events.get(e["customer_id"], []))
                    converted += int(won)
                    if end <= now:
                        matured += 1
                        matured_converted += int(won)
                count = len(exposed)
                matured_rate = matured_converted / matured if matured else None
                matured_rates[arm["key"]] = matured_rate
                result.append({
                    "variant": arm["key"], "exposed_customers": count,
                    "converted_customers": converted,
                    "conversion_rate": converted / count if count else None,
                    "matured_customers": matured,
                    "pending_customers": count - matured,
                    "matured_converted_customers": matured_converted,
                    "matured_conversion_rate": matured_rate,
                    "matured_wilson_95": wilson_95(matured_converted, matured),
                })
            control_rate = matured_rates[exp["control"]]
            for row in result:
                rate = row["matured_conversion_rate"]
                row["observed_difference_pp"] = (
                    round(100 * (rate - control_rate), 4)
                    if rate is not None and control_rate is not None else None
                )
            observed = {item["variant"]: item["exposed_customers"] for item in result}
            weights = {item["key"]: item["weight"] for item in exp["variants"]}
            return {
                "experiment_id": experiment_id, "control": exp["control"],
                "metric_event": exp["metric_event"], "window_days": exp["window_days"],
                "results": result,
                "srm": sample_ratio_diagnostics(observed, weights),
                "causal_claim": False,
                "note": "Matured Wilson intervals are descriptive. Provisional conversions have incomplete follow-up; no causal or significance claim.",
                "source": "synthetic_and_observed" if any(e["synthetic"] for e in unique.values()) else "observed",
            }
        return self._read(analyze)

    def create_journey(self, data: dict[str, Any]) -> dict[str, Any]:
        document = dict(data, active=False, created_at=_iso(_now()), synthetic=False)

        def create(tx: Any) -> dict[str, Any]:
            if document["segment_id"]:
                _require(tx, "segments", document["segment_id"])
            for step in document["steps"]:
                creative = _require(tx, "creatives", step["creative_id"])
                if creative["channel"] != step["channel"]:
                    raise GrowthConflict("creative channel does not match journey step")
                if creative.get("synthetic"):
                    raise GrowthConflict("synthetic creative cannot enter business journey")
                if step["offer_id"] is not None:
                    offer = _require(tx, "offers", step["offer_id"])
                    if offer.get("synthetic"):
                        raise GrowthConflict("synthetic offer cannot enter business journey")
            tx.put("journeys", data["journey_id"], document, new=True)
            return document
        return self._write(create)

    def activate_journey(self, journey_id: str) -> dict[str, Any]:
        def activate(tx: Any) -> dict[str, Any]:
            row = _require(tx, "journeys", journey_id)
            row["active"] = True
            tx.put("journeys", journey_id, row)
            return row
        return self._write(activate)

    def stop_journey(self, journey_id: str) -> dict[str, Any]:
        """Stop future scheduling and block pending outbound gateway submissions."""
        def stop(tx: Any) -> dict[str, Any]:
            journey = _require(tx, "journeys", journey_id)
            journey["active"] = False
            journey["stopped_at"] = _iso(_now())
            tx.put("journeys", journey_id, journey)
            for job in tx.all("jobs"):
                if job["journey_id"] == journey_id and job["status"] == "pending":
                    job["status"] = "suppressed"
                    tx.put("jobs", job["job_id"], job)
            for delivery in tx.all("deliveries"):
                if delivery["journey_id"] == journey_id and delivery["status"] == "queued":
                    delivery["status"] = "suppressed"
                    tx.put("deliveries", delivery["delivery_id"], delivery)
            return journey
        return self._write(stop)

    def ingest_event(self, data: dict[str, Any]) -> dict[str, Any]:
        return self._write(lambda tx: self._ingest_event(tx, data))

    def _ingest_event(self, tx: Any, data: dict[str, Any]) -> dict[str, Any]:
        customer = _require(tx, "customers", data["customer_id"])
        event = dict(
            data,
            occurred_at=data.get("occurred_at") or _iso(_now()),
            ingested_at=_iso(_now()),
            synthetic=bool(customer.get("synthetic", False)),
        )
        prior = tx.get("events", event["event_id"])
        if prior is not None:
            supplied = {k: v for k, v in data.items()
                        if k != "occurred_at" or v is not None}
            comparable = {k: prior.get(k) for k in supplied}
            if comparable != supplied:
                raise GrowthConflict("event identity reused with different content")
            return {"event": prior, "new_enrollments": 0, "deduplicated": True}
        tx.put("events", event["event_id"], event, new=True)
        started = 0
        # Historical backfills must not schedule unrequested customer contact.
        occurred = datetime.fromisoformat(event["occurred_at"])
        fresh = _now() - timedelta(hours=24) <= occurred <= _now() + timedelta(minutes=5)
        if not fresh or not customer["consent"]:
            return {"event": event, "new_enrollments": 0, "deduplicated": False}
        for journey in tx.all("journeys"):
            if (journey["trigger_event"] != event["name"]
                    or _journey_block_reason(tx, customer, journey) is not None):
                continue
            job_id = "job_" + journey["journey_id"] + "_" + event["event_id"] + "_0"
            job = {"job_id": job_id, "journey_id": journey["journey_id"],
                   "customer_id": customer["customer_id"], "step_index": 0,
                   "status": "pending", "due_at": _iso(_now() + timedelta(
                       seconds=journey["steps"][0]["delay_seconds"])),
                   "synthetic": customer.get("synthetic", False)}
            tx.put("jobs", job_id, job, new=True)
            started += 1
        return {"event": event, "new_enrollments": started, "deduplicated": False}

    def process_due(self, *, limit: int = 50) -> dict[str, Any]:
        def process(tx: Any) -> dict[str, Any]:
            processed = []
            now = _now()
            due = sorted((j for j in tx.all("jobs") if j["status"] == "pending"
                          and datetime.fromisoformat(j["due_at"]) <= now),
                         key=lambda j: (j["due_at"], j["job_id"]))
            for job in due[:limit]:
                customer = _require(tx, "customers", job["customer_id"])
                journey = _require(tx, "journeys", job["journey_id"])
                if _journey_block_reason(tx, customer, journey) is not None:
                    job["status"] = "suppressed"
                    tx.put("jobs", job["job_id"], job)
                    processed.append({"job_id": job["job_id"], "status": "suppressed"})
                    continue
                step = journey["steps"][job["step_index"]]
                delivery = {
                    "delivery_id": "del_" + job["job_id"], "job_id": job["job_id"],
                    "journey_id": job["journey_id"], "customer_id": job["customer_id"],
                    "step_index": job["step_index"], "channel": step["channel"],
                    "creative_id": step["creative_id"], "offer_id": step["offer_id"],
                    "status": "simulated" if customer.get("synthetic") else "queued",
                    "created_at": _iso(now), "synthetic": bool(customer.get("synthetic")),
                }
                tx.put("deliveries", delivery["delivery_id"], delivery, new=True)
                job["status"] = "dispatched"
                tx.put("jobs", job["job_id"], job)
                processed.append({"job_id": job["job_id"], "status": delivery["status"],
                                  "delivery_id": delivery["delivery_id"]})
            return {"processed": processed, "count": len(processed)}
        return self._write(process)

    def reserve_external_submission(self, delivery_id: str) -> dict[str, Any]:
        """Atomically reserve a first-party delivery intent for a trusted adapter.

        No automatic retry follows a network-uncertain submission: the receiver
        must reconcile the idempotency key before an operator tries again.
        """
        def reserve(tx: Any) -> dict[str, Any]:
            delivery = _require(tx, "deliveries", delivery_id)
            if delivery["synthetic"] or delivery["status"] != "queued":
                raise GrowthConflict("only real queued deliveries can be submitted")
            journey = _require(tx, "journeys", delivery["journey_id"])
            customer = _require(tx, "customers", delivery["customer_id"])
            reason = _journey_block_reason(tx, customer, journey)
            if reason is not None:
                raise GrowthConflict(reason)
            if delivery.get("dispatch_state") is not None:
                raise GrowthConflict("delivery already reserved for submission")
            creative = _require(tx, "creatives", delivery["creative_id"])
            offer = (tx.get("offers", delivery["offer_id"])
                     if delivery["offer_id"] else None)
            delivery["dispatch_state"] = "sending"
            delivery["dispatch_reserved_at"] = _iso(_now())
            tx.put("deliveries", delivery_id, delivery)
            return {
                "delivery_id": delivery_id, "channel": delivery["channel"],
                "customer_id": delivery["customer_id"], "creative": creative,
                "offer": offer, "idempotency_key": delivery_id,
            }
        return self._write(reserve)

    def finish_external_submission(self, delivery_id: str, *, accepted: bool,
                                   reason: str) -> dict[str, Any]:
        def finish(tx: Any) -> dict[str, Any]:
            delivery = _require(tx, "deliveries", delivery_id)
            if delivery.get("dispatch_state") != "sending":
                raise GrowthConflict("delivery submission is not reserved")
            delivery["dispatch_state"] = "accepted" if accepted else "uncertain"
            delivery["dispatch_note"] = reason[:180]
            if accepted and delivery["status"] == "queued":
                delivery["status"] = "submitted"
            tx.put("deliveries", delivery_id, delivery)
            return delivery
        return self._write(finish)

    def record_receipt(self, delivery_id: str, data: dict[str, Any], *,
                       permit_simulation: bool) -> dict[str, Any]:
        def apply(tx: Any) -> dict[str, Any]:
            delivery = _require(tx, "deliveries", delivery_id)
            receipt_id = data["provider_event_id"]
            prior = tx.get("receipts", receipt_id)
            if prior is not None:
                if prior["delivery_id"] != delivery_id or prior["status"] != data["status"]:
                    raise GrowthConflict("provider receipt identity conflict")
                return {"delivery": delivery, "deduplicated": True}
            if delivery["synthetic"] and not permit_simulation:
                raise GrowthConflict("synthetic delivery receipts are disabled in production")
            if delivery["status"] not in {"queued", "submitted", "simulated"}:
                raise GrowthConflict("delivery already has a final receipt")
            if not permit_simulation and delivery.get("dispatch_state") not in {"sending", "accepted", "uncertain"}:
                raise GrowthConflict("external delivery must be submitted before receipt")
            receipt = dict(data, delivery_id=delivery_id,
                           synthetic=bool(delivery["synthetic"]))
            tx.put("receipts", receipt_id, receipt, new=True)
            delivery["status"] = data["status"]
            delivery["provider_event_id"] = receipt_id
            tx.put("deliveries", delivery_id, delivery)
            if data["status"] == "delivered":
                journey = _require(tx, "journeys", delivery["journey_id"])
                next_step = delivery["step_index"] + 1
                if journey["active"] and next_step < len(journey["steps"]):
                    job_id = delivery["job_id"].rsplit("_", 1)[0] + "_" + str(next_step)
                    next_job = {
                        "job_id": job_id, "journey_id": delivery["journey_id"],
                        "customer_id": delivery["customer_id"], "step_index": next_step,
                        "status": "pending",
                        "due_at": _iso(_now() + timedelta(
                            seconds=journey["steps"][next_step]["delay_seconds"])),
                        "synthetic": delivery["synthetic"],
                    }
                    tx.put("jobs", job_id, next_job, new=True)
            return {"delivery": delivery, "deduplicated": False}
        return self._write(apply)

    def overview(self) -> dict[str, Any]:
        def overview(tx: Any) -> dict[str, Any]:
            names = ("customers", "events", "segments", "journeys", "experiments",
                     "exposures", "deliveries", "offers", "creatives")
            counts = {name: len(tx.all(name)) for name in names}
            return {
                "counts": counts, "backend": "postgresql",
                "data_origin": "synthetic_and_observed" if tx.get("meta", "demo-seeded") else "observed",
                "external_delivery": "not_configured",
                "note": "Dispatch records are not proof of messages delivered by external providers.",
            }
        return self._read(overview)
