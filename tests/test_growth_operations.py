from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import os
from uuid import uuid4

import pytest

pytest.importorskip("pydantic")

from growthevo.web.growth_ops import GrowthOperations
from growthevo.web.growth_schemas import CustomerInput, EventInput, ExposureInput
from growthevo.web.growth_seed import seed_records
from growthevo.web.growth_store import GrowthConflict, GrowthStore


class _Tx:
    def __init__(self, records):
        self.records = records

    def get(self, kind, key):
        return deepcopy(self.records.get((kind, key)))

    def all(self, kind, *, limit=2000):
        return [deepcopy(v) for (name, _), v in sorted(self.records.items())
                if name == kind][:limit]

    def for_customer(self, kind, customer_id, *, limit=2000):
        return [deepcopy(v) for (name, _), v in sorted(self.records.items())
                if name == kind and v.get("customer_id") == customer_id][:limit]

    def put(self, kind, key, data, *, new=False):
        if new and (kind, key) in self.records:
            raise GrowthConflict("already exists")
        self.records[(kind, key)] = deepcopy(data)


class _FakeStore:
    def __init__(self):
        self.records = {}

    def run(self, scope, operation, *, write=False):
        return operation(_Tx(self.records))

    def seed(self):
        for kind, key, item in seed_records():
            _Tx(self.records).put(kind, key, item, new=True)


def _event(event_id, customer_id, name):
    return EventInput(event_id=event_id, customer_id=customer_id,
                      name=name).model_dump(mode="json")


def test_db_demo_fixtures_are_explicit_and_coherent():
    fake = _FakeStore()
    fake.seed()
    service = GrowthOperations(fake, "test")
    profile = service.profile("demo_customer_01")
    assert profile["customer"]["synthetic"] is True
    assert "demo_new_customers" in profile["segments"]
    report = service.report("demo_first_purchase")
    assert report["causal_claim"] is False
    assert report["source"] == "synthetic_and_observed"
    assert [row["exposed_customers"] for row in report["results"]] == [6, 6]
    assert [row["converted_customers"] for row in report["results"]] == [2, 4]


def test_synthetic_events_keep_customer_provenance_across_feedback():
    fake = _FakeStore()
    fake.seed()
    service = GrowthOperations(fake, "test")
    synthetic = service.ingest_event(_event("demo_new_purchase", "demo_customer_01", "purchase"))
    assert synthetic["event"]["synthetic"] is True
    assert service.ingest_event(_event("demo_new_purchase", "demo_customer_01", "purchase"))["deduplicated"]
    service.create("customers", "customer_real_provenance", {
        "customer_id": "customer_real_provenance", "attributes": {}, "consent": True
    })
    observed = service.ingest_event(_event("real_purchase", "customer_real_provenance", "purchase"))
    assert observed["event"]["synthetic"] is False
    assert all(x["synthetic"] for x in service.profile("demo_customer_01")["events"])
    assert all(not x["synthetic"] for x in service.profile("customer_real_provenance")["events"])


def test_assignment_is_sticky_and_exposure_is_idempotent():
    fake = _FakeStore()
    fake.seed()
    service = GrowthOperations(fake, "test")
    payload = ExposureInput(
        customer_id="demo_customer_01", request_id="newrequest_01",
        surface="app_home",
    ).model_dump(mode="json")
    first = service.expose("demo_first_purchase", payload)
    assert service.expose("demo_first_purchase", payload) == first
    second = service.expose("demo_first_purchase", payload | {"request_id": "newrequest_02"})
    assert first["variant"] == second["variant"]
    with pytest.raises(GrowthConflict, match="exposure request identity"):
        service.expose("demo_first_purchase", payload | {"customer_id": "demo_customer_02"})
    with pytest.raises(GrowthConflict, match="no consent"):
        service.expose("demo_first_purchase", payload | {
            "request_id": "newrequest_03", "customer_id": "demo_customer_12",
        })


def test_event_enrolls_journey_once_and_requires_delivery_receipt():
    fake = _FakeStore()
    fake.seed()
    service = GrowthOperations(fake, "test")
    event = _event("signup_fresh_01", "demo_customer_01", "signup")
    result = service.ingest_event(event)
    assert result["new_enrollments"] == 1
    assert service.ingest_event(event)["deduplicated"] is True
    processed = service.process_due(limit=50)
    selected = next(x for x in processed["processed"] if "signup_fresh_01" in x["job_id"])
    assert selected["status"] == "simulated"
    delivery_id = selected["delivery_id"]
    receipt = {"provider_event_id": "receipt_test_01", "status": "delivered",
               "occurred_at": datetime.now(timezone.utc).isoformat()}
    applied = service.record_receipt(delivery_id, receipt, permit_simulation=True)
    assert applied["delivery"]["status"] == "delivered"
    assert service.record_receipt(delivery_id, receipt, permit_simulation=True)["deduplicated"]
    assert any(j["step_index"] == 1 and "signup_fresh_01" in j["job_id"]
               for j in service.list("jobs"))


def test_consent_suppresses_journey_and_duplicate_event_conflicts():
    fake = _FakeStore()
    fake.seed()
    service = GrowthOperations(fake, "test")
    event = _event("signup_not_allowed", "demo_customer_12", "signup")
    assert service.ingest_event(event)["new_enrollments"] == 0
    with pytest.raises(GrowthConflict, match="event identity"):
        service.ingest_event(event | {"name": "purchase"})



def test_external_dispatch_is_scoped_consent_gated_and_cannot_replay():
    fake = _FakeStore()
    fake.seed()
    service = GrowthOperations(fake, "test")
    # Synthetic delivery cannot be promoted into a real channel submission.
    delivery = service.process_due()["processed"][0]["delivery_id"]
    with pytest.raises(GrowthConflict, match="only real queued"):
        service.reserve_external_submission(delivery)


def test_channel_webhook_rejects_untrusted_or_insecure_hosts():
    from growthevo.web.growth_channels import ChannelWebhook, ChannelConfigurationError
    with pytest.raises(ChannelConfigurationError):
        ChannelWebhook("http://api.example.com/callback", "x" * 20, {"api.example.com"})
    with pytest.raises(ChannelConfigurationError):
        ChannelWebhook("https://attacker.example.com/callback", "x" * 20, {"api.example.com"})
    with pytest.raises(ChannelConfigurationError):
        ChannelWebhook("https://api.example.com/callback", "short", {"api.example.com"})
    client = ChannelWebhook("https://api.example.com/callback", "x" * 20, {"api.example.com"})
    assert client.url.startswith("https://")




def test_channel_adapter_honors_idempotency_headers_and_network_fail_closed(monkeypatch):
    import json
    from urllib.error import URLError
    from growthevo.web import growth_channels

    captured = []

    class Response:
        status = 202

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

    class Accepted:
        def open(self, request, timeout):
            captured.append((request, timeout))
            return Response()

    gateway = growth_channels.ChannelWebhook(
        "https://gateway.example.test/submit", "x" * 30,
        {"gateway.example.test"},
    )
    monkeypatch.setattr(growth_channels, "build_opener", lambda *_args: Accepted())
    assert gateway.submit({"idempotency_key": "delivery_unique_01", "channel": "email"})
    request, timeout = captured[0]
    assert request.get_method() == "POST"
    assert request.get_header("Idempotency-key") == "delivery_unique_01"
    assert request.get_header("Authorization") == "Bearer " + "x" * 30
    assert json.loads(request.data)["channel"] == "email"
    assert timeout == 5

    class Unavailable:
        def open(self, _request, timeout):
            raise URLError("unreachable")

    monkeypatch.setattr(growth_channels, "build_opener", lambda *_args: Unavailable())
    assert gateway.submit({"idempotency_key": "delivery_unique_01"}) is False


def test_real_gateway_receipt_requires_prior_submission_and_profile_consent():
    fake = _FakeStore()
    service = GrowthOperations(fake, "test")
    service.create("customers", "customer_real", {
        "customer_id": "customer_real", "attributes": {"lifecycle": "new"}, "consent": True,
    })
    service.create("creatives", "creative_real", {
        "creative_id": "creative_real", "channel": "email",
        "title": "Welcome", "body": "Your welcome message",
    })
    service.create_journey({
        "journey_id": "journey_real", "name": "Real welcome",
        "trigger_event": "signup", "segment_id": None,
        "steps": [{"channel": "email", "creative_id": "creative_real",
                   "offer_id": None, "delay_seconds": 0}],
    })
    service.activate_journey("journey_real")
    service.ingest_event(_event("event_real", "customer_real", "signup"))
    delivery_id = service.process_due()["processed"][0]["delivery_id"]
    receipt = {"provider_event_id": "receipt_real", "status": "delivered",
               "occurred_at": datetime.now(timezone.utc).isoformat()}
    with pytest.raises(GrowthConflict, match="must be submitted"):
        service.record_receipt(delivery_id, receipt, permit_simulation=False)
    command = service.reserve_external_submission(delivery_id)
    assert command["idempotency_key"] == delivery_id
    with pytest.raises(GrowthConflict, match="already reserved"):
        service.reserve_external_submission(delivery_id)
    service.finish_external_submission(delivery_id, accepted=True, reason="gateway accepted")
    assert service.record_receipt(delivery_id, receipt, permit_simulation=False)["delivery"]["status"] == "delivered"
    assert service.update_customer("customer_real", {"consent": False})["consent"] is False
    assert service.ingest_event(_event("event_real_second", "customer_real", "signup"))["new_enrollments"] == 0



def test_stopped_journey_suppresses_pending_dispatch_and_stale_submit():
    fake = _FakeStore()
    service = GrowthOperations(fake, "test")
    service.create("customers", "stop_customer", {
        "customer_id": "stop_customer", "attributes": {}, "consent": True,
    })
    service.create("creatives", "stop_creative", {
        "creative_id": "stop_creative", "channel": "email",
        "title": "Example", "body": "Only an example",
    })
    service.create_journey({
        "journey_id": "stop_flow", "name": "Stopping test",
        "trigger_event": "signup", "segment_id": None,
        "steps": [{"channel": "email", "creative_id": "stop_creative",
                   "offer_id": None, "delay_seconds": 0}],
    })
    service.activate_journey("stop_flow")
    service.ingest_event(_event("stop_event", "stop_customer", "signup"))
    delivery_id = service.process_due()["processed"][0]["delivery_id"]
    assert service.list("deliveries")[0]["status"] == "queued"
    service.stop_journey("stop_flow")
    assert service.list("deliveries")[0]["status"] == "suppressed"
    with pytest.raises(GrowthConflict, match="only real queued"):
        service.reserve_external_submission(delivery_id)

    # Second gate blocks an accidentally stale queued record as well.
    fake.records[("deliveries", delivery_id)]["status"] = "queued"
    with pytest.raises(GrowthConflict, match="journey is stopped"):
        service.reserve_external_submission(delivery_id)


def test_postgres_demo_survives_store_recreation_when_configured():
    database_url = os.getenv("GROWTHEVO_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("real PostgreSQL is only exercised in the persistence CI job")
    from growthevo.web.persistence import PostgresStore

    scope = "growth-test-" + uuid4().hex
    first = PostgresStore(database_url, seed_reference=False)
    second = None
    try:
        store = GrowthStore(first)
        store.ensure_demo(scope)
        service = GrowthOperations(store, scope)
        assert service.report("demo_first_purchase")["results"][0]["exposed_customers"] == 6
        event = _event("persisted_new_event", "demo_customer_01", "signup")
        assert service.ingest_event(event)["new_enrollments"] == 1
        second = PostgresStore(database_url, seed_reference=False)
        recovered = GrowthOperations(GrowthStore(second), scope)
        assert recovered.profile("demo_customer_01")["customer"]["synthetic"]
        assert recovered.ingest_event(event)["deduplicated"] is True
        assert len([j for j in recovered.list("jobs") if "persisted_new_event" in j["job_id"]]) == 1
    finally:
        if second is not None:
            second.close()
        first.close()


def test_segment_mutation_suppresses_queued_journey_and_external_dispatch():
    fake = _FakeStore()
    service = GrowthOperations(fake, "test")
    service.create("customers", "segment_customer", {
        "customer_id": "segment_customer",
        "attributes": {"lifecycle": "new"}, "consent": True,
    })
    service.create("segments", "segment_new", {
        "segment_id": "segment_new", "name": "New users",
        "equals": {"lifecycle": "new"},
    })
    service.create("creatives", "segment_creative", {
        "creative_id": "segment_creative", "channel": "email",
        "title": "Welcome", "body": "Example message",
    })
    service.create_journey({
        "journey_id": "segment_journey", "name": "Lifecycle welcome",
        "trigger_event": "signup", "segment_id": "segment_new",
        "steps": [{"channel": "email", "creative_id": "segment_creative",
                   "offer_id": None, "delay_seconds": 0}],
    })
    service.activate_journey("segment_journey")
    assert service.ingest_event(_event("segment_signup_one", "segment_customer", "signup"))[
        "new_enrollments"
    ] == 1
    service.update_customer("segment_customer", {"attributes": {"lifecycle": "returning"}})
    assert service.process_due()["processed"][0]["status"] == "suppressed"
    assert service.list("deliveries") == []

    service.update_customer("segment_customer", {"attributes": {"lifecycle": "new"}})
    assert service.ingest_event(_event("segment_signup_two", "segment_customer", "signup"))[
        "new_enrollments"
    ] == 1
    delivery_id = service.process_due()["processed"][0]["delivery_id"]
    service.update_customer("segment_customer", {"attributes": {"lifecycle": "returning"}})
    with pytest.raises(GrowthConflict, match="no longer matches journey segment"):
        service.reserve_external_submission(delivery_id)


def test_growth_postgres_scopes_isolate_identical_ids_and_replicas():
    database_url = os.getenv("GROWTHEVO_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("requires PostgreSQL in persistence CI")
    from growthevo.web.persistence import PostgresStore

    first = PostgresStore(database_url, seed_reference=False)
    second = PostgresStore(database_url, seed_reference=False)
    tenant_a = "growth-scope-a-" + uuid4().hex
    tenant_b = "growth-scope-b-" + uuid4().hex
    customer_id = "shared_customer_id"
    try:
        a = GrowthOperations(GrowthStore(first), tenant_a)
        b = GrowthOperations(GrowthStore(second), tenant_b)
        a.create("customers", customer_id, {
            "customer_id": customer_id, "attributes": {"region": "A"},
            "consent": True,
        })
        b.create("customers", customer_id, {
            "customer_id": customer_id, "attributes": {"region": "B"},
            "consent": False,
        })
        assert a.profile(customer_id)["customer"]["attributes"]["region"] == "A"
        assert a.customer_directory(query="shared_customer", consent=True)["matched"] == 1
        assert b.customer_directory(query="shared_customer", consent=True)["matched"] == 0
        assert b.customer_directory()["items"][0]["attributes"]["region"] == "B"
        assert a.customer_directory()["counts"]["total"] == 1
        assert b.customer_directory()["counts"]["authorized"] == 0
        assert b.profile(customer_id)["customer"]["attributes"]["region"] == "B"
        a.ingest_event(_event("event_visible_only_a", customer_id, "signup"))
        assert len(a.profile(customer_id)["events"]) == 1
        assert b.profile(customer_id)["events"] == []
        assert a.profile(customer_id)["customer"]["consent"] is True
        assert b.profile(customer_id)["customer"]["consent"] is False
        # Different replicas still see writes for the SAME scoped principal.
        replica = GrowthOperations(GrowthStore(second), tenant_a)
        assert replica.profile(customer_id)["events"][0]["event_id"] == "event_visible_only_a"
    finally:
        second.close()
        first.close()


def test_growth_postgres_concurrent_replicas_dispatch_at_most_once():
    database_url = os.getenv("GROWTHEVO_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("requires PostgreSQL in persistence CI")
    from concurrent.futures import ThreadPoolExecutor
    from growthevo.web.persistence import PostgresStore

    scope = "growth-concurrent-" + uuid4().hex
    first = PostgresStore(database_url, seed_reference=False)
    second = PostgresStore(database_url, seed_reference=False)
    try:
        store_first = GrowthStore(first)
        store_first.ensure_demo(scope)
        ops_a = GrowthOperations(store_first, scope)
        ops_b = GrowthOperations(GrowthStore(second), scope)
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(
                lambda service: service.process_due(limit=20),
                (ops_a, ops_b),
            ))
        delivery_id = "del_job_demo_welcome_flow_demo_signup_01_0"
        assert len([row for row in ops_a.list("deliveries")
                    if row["delivery_id"] == delivery_id]) == 1
        assert sum(result["count"] for result in outcomes) == 1
        assert ops_a.list("deliveries") == ops_b.list("deliveries")
    finally:
        second.close()
        first.close()


def test_contextual_personalization_uses_stable_logged_propensities():
    from growthevo.web.growth_personalization import ContextualPersonalizer, CONTROL_FLOOR

    fake = _FakeStore()
    fake.seed()
    personalizer = ContextualPersonalizer(fake, "test")
    payload = {
        "customer_id": "demo_customer_01", "request_id": "request_personalized_01",
        "placement": "checkout", "candidate_action_ids": [
            "NO_TREATMENT", "free_shipping", "coupon_10",
        ],
        "consent_state": True, "frequency_remaining": 3,
        "budget_remaining": 100.0,
    }
    decision = personalizer.decide(payload)
    assert decision["causal_claim"] is False
    assert decision["exposure_confirmed"] is False
    assert decision["feature_context"]["version"] == "observed-v1"
    assert decision["feature_context"]["as_of"] == decision["created_at"]
    assert decision["constraint_snapshot"]["budget_remaining"] == 100.0
    assert set(decision["eligible_action_ids"]) == set(decision["action_distribution"])
    assert decision["action_distribution"]["NO_TREATMENT"] == CONTROL_FLOOR
    assert abs(sum(decision["action_distribution"].values()) - 1) < 1e-12
    assert decision["propensity"] == decision["action_distribution"][decision["action_id"]]
    assert personalizer.decide(payload) == decision
    with pytest.raises(GrowthConflict, match="idempotency"):
        personalizer.decide(payload | {"budget_remaining": 0})
    exposure = personalizer.confirm_exposure(payload["request_id"], "checkout")
    assert exposure["decision_id"] == decision["decision_id"]
    assert personalizer.confirm_exposure(payload["request_id"], "checkout") == exposure
    assert personalizer.metrics()["confirmed_exposures"] == 1
    with pytest.raises(GrowthConflict, match="surface"):
        personalizer.confirm_exposure(payload["request_id"], "wrong_surface")
    GrowthOperations(fake, "test").update_customer("demo_customer_01", {"consent": False})
    with pytest.raises(GrowthConflict, match="consent withdrawn"):
        personalizer.decide(payload)



def test_contextual_personalization_cold_start_holdout_and_matured_feedback():
    from datetime import timedelta
    from growthevo.web.growth_personalization import ContextualPersonalizer

    fake = _FakeStore()
    fake.seed()
    service = ContextualPersonalizer(fake, "test")
    payload = {
        "customer_id": "demo_customer_01", "request_id": "request_feedback_01",
        "placement": "checkout", "candidate_action_ids": [
            "NO_TREATMENT", "free_shipping", "coupon_10",
        ],
        "consent_state": True, "frequency_remaining": 3,
        "budget_remaining": 100.0,
    }
    started = datetime.now(timezone.utc) - timedelta(days=10)
    actions = ["NO_TREATMENT", "free_shipping", "coupon_10"]
    for action in actions:
        for index in range(20):
            customer_id = f"feedback_{action}_{index}"
            key = f"observed_{action}_{index}"
            fake.records[("personalization_exposures", key)] = {
                "request_id": key, "customer_id": customer_id, "cohort": "new",
                "action_id": action, "occurred_at": started.isoformat(), "synthetic": True,
            }
            converted = (
                (action == "NO_TREATMENT" and index < 4)
                or (action == "free_shipping" and index < 16)
                or (action == "coupon_10" and index < 2)
            )
            if converted:
                fake.records[("events", "purchase_" + key)] = {
                    "event_id": "purchase_" + key, "customer_id": customer_id,
                    "name": "purchase", "occurred_at": (
                        started + timedelta(days=1)
                    ).isoformat(), "synthetic": True,
                }
    fake.records[("personalization_exposures", "duplicate_old_exposure")] = {
        "request_id": "duplicate_old_exposure",
        "customer_id": "feedback_free_shipping_0",
        "cohort": "new", "action_id": "coupon_10",
        "occurred_at": (started + timedelta(seconds=1)).isoformat(), "synthetic": True,
    }
    decision = service.decide(payload)
    assert decision["learning_status"] == "matured"
    assert decision["matured_sample_counts"] == {action: 20 for action in actions}
    assert decision["action_distribution"]["free_shipping"] > (
        decision["action_distribution"]["coupon_10"]
    )
    assert decision["action_distribution"]["NO_TREATMENT"] >= .35
    denied = service.decide(payload | {
        "request_id": "request_feedback_denied", "frequency_remaining": 0,
    })
    assert denied["action_id"] == "NO_TREATMENT"
    assert denied["propensity"] == 1.0


def test_experiment_report_respects_followup_window_and_srm():
    from datetime import timedelta

    fake = _FakeStore()
    fake.seed()
    service = GrowthOperations(fake, "test")
    report = service.report("demo_first_purchase")
    assert report["srm"]["status"] == "insufficient_exposures"
    assert all(row["matured_customers"] == 0 for row in report["results"])
    assert all(row["matured_conversion_rate"] is None for row in report["results"])
    assert all(row["observed_difference_pp"] is None for row in report["results"])
    assert sum(row["converted_customers"] for row in report["results"]) == 6

    older = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    for (kind, key), row in fake.records.items():
        if kind == "exposures" and row["experiment_id"] == "demo_first_purchase":
            row["occurred_at"] = older
        if kind == "events" and row["name"] == "purchase":
            row["occurred_at"] = (datetime.now(timezone.utc) - timedelta(days=9)).isoformat()
    matured = service.report("demo_first_purchase")
    assert all(row["matured_customers"] == 6 for row in matured["results"])
    assert all(row["pending_customers"] == 0 for row in matured["results"])
    assert all(row["matured_wilson_95"] is not None for row in matured["results"])
    assert matured["results"][1]["observed_difference_pp"] == pytest.approx(33.3333, abs=0.0001)


def test_srm_monitor_and_wilson_bounds():
    from growthevo.web.growth_statistics import sample_ratio_diagnostics, wilson_95

    assert sample_ratio_diagnostics({"A": 50, "B": 50}, {"A": 50, "B": 50})["status"] == "pass"
    mismatch = sample_ratio_diagnostics({"A": 95, "B": 5}, {"A": 50, "B": 50})
    assert mismatch["status"] == "warning"
    assert mismatch["p_value"] < 0.01
    assert sample_ratio_diagnostics({"A": 20, "B": 20, "C": 20},
                                    {"A": 33, "B": 33, "C": 34})["status"] == "pass"
    sparse = sample_ratio_diagnostics({"A": 49, "B": 1},
                                     {"A": 99, "B": 1})
    assert sparse["status"] == "insufficient_exposures"
    assert sparse["p_value"] is None
    assert wilson_95(0, 0) is None
    assert 0 <= wilson_95(3, 10)[0] <= .3 <= wilson_95(3, 10)[1] <= 1



def test_offline_ope_reuses_logged_probabilities_without_promoting_policy():
    from datetime import timedelta
    from growthevo.web.growth_personalization import ContextualPersonalizer

    fake = _FakeStore()
    observed_at = datetime.now(timezone.utc) - timedelta(days=12)
    for index in range(80):
        control = index < 40
        customer_id = f"ope_customer_{index:02d}"
        request_id = f"ope_request_{index:02d}"
        decision_id = f"ope_decision_{index:02d}"
        action = "NO_TREATMENT" if control else "free_shipping"
        fake.records[("personalizations", request_id)] = {
            "request_id": request_id, "decision_id": decision_id,
            "customer_id": customer_id, "action_id": action,
            "action_distribution": {"NO_TREATMENT": 0.5, "free_shipping": 0.5},
            "propensity": 0.5, "synthetic": True,
        }
        fake.records[("personalization_exposures", request_id)] = {
            "request_id": request_id, "decision_id": decision_id,
            "customer_id": customer_id, "action_id": action,
            "occurred_at": observed_at.isoformat(), "synthetic": True,
        }
        converts = (index < 12) or (40 <= index < 56)
        if converts:
            fake.records[("events", "ope_purchase_" + request_id)] = {
                "event_id": "ope_purchase_" + request_id,
                "name": "purchase", "customer_id": customer_id,
                "occurred_at": (observed_at + timedelta(days=1)).isoformat(),
                "synthetic": True,
            }

    personalizer = ContextualPersonalizer(fake, "test")
    assert personalizer.offline_evidence("NO_TREATMENT")["status"] == "insufficient_evidence"
    control = personalizer.offline_evidence("NO_TREATMENT", synthetic=True)
    assert control["status"] == "diagnostic_only"
    assert control["matured_units"] == 80
    assert control["observed_target_units"] == 40
    assert control["estimate"]["ips_conversion_rate"] == pytest.approx(0.3)
    assert control["estimate"]["effective_sample_size"] > 0
    assert control["promotion_allowed"] is False
    assert control["causal_claim"] is False
    treatment = personalizer.offline_evidence("free_shipping", synthetic=True)
    assert treatment["estimate"]["ips_conversion_rate"] == pytest.approx(0.4)

    # One unsupported target decision invalidates evaluation of the entire
    # population rather than quietly selecting favorable supported records.
    changed = fake.records[("personalizations", "ope_request_60")]
    changed["action_distribution"] = {"NO_TREATMENT": 0.0, "free_shipping": 1.0}
    changed["propensity"] = 1.0
    unsupported = personalizer.offline_evidence("NO_TREATMENT", synthetic=True)
    assert unsupported["status"] == "unsupported_target_policy"
    assert unsupported["estimate"] is None


def test_offline_ope_fails_on_tampered_exposure_binding():
    from datetime import timedelta
    from growthevo.web.growth_personalization import ContextualPersonalizer

    fake = _FakeStore()
    fake.records[("personalizations", "audit_req")] = {
        "request_id": "audit_req", "decision_id": "decision_one",
        "customer_id": "customer_one", "action_id": "NO_TREATMENT",
        "action_distribution": {"NO_TREATMENT": 1.0},
        "propensity": 1.0, "synthetic": False,
    }
    fake.records[("personalization_exposures", "audit_req")] = {
        "request_id": "audit_req", "decision_id": "different_decision",
        "customer_id": "customer_one", "action_id": "NO_TREATMENT",
        "occurred_at": (datetime.now(timezone.utc) - timedelta(days=10)).isoformat(),
        "synthetic": False,
    }
    with pytest.raises(GrowthConflict, match="evidence disagree"):
        ContextualPersonalizer(fake, "test").offline_evidence("NO_TREATMENT")


def test_customer_profile_revision_prevents_lost_consent_update():
    service = GrowthOperations(_FakeStore(), "test")
    service.create("customers", "revision_customer", {
        "customer_id": "revision_customer", "attributes": {"plan": "basic"},
        "consent": True,
    })
    original = service.profile("revision_customer")
    service.update_customer("revision_customer", {"consent": False})
    with pytest.raises(GrowthConflict, match="customer changed"):
        service.update_customer("revision_customer", {
            "attributes": {"plan": "pro"}, "consent": True,
            "expected_revision": original["revision"],
        })
    current = service.profile("revision_customer")
    assert current["customer"]["consent"] is False
    assert current["customer"]["attributes"]["plan"] == "basic"
    assert current["revision"] != original["revision"]
    service.update_customer("revision_customer", {
        "attributes": {"plan": "pro"}, "expected_revision": current["revision"],
    })
    assert service.profile("revision_customer")["customer"]["attributes"]["plan"] == "pro"


def test_customer_directory_exceeds_legacy_scan_limit():
    database_url = os.getenv("GROWTHEVO_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("requires PostgreSQL in persistence CI")
    from growthevo.web.persistence import PostgresStore

    store = PostgresStore(database_url, seed_reference=False)
    scope = "directory-scale-" + uuid4().hex
    try:
        growth = GrowthStore(store)

        def populate(tx):
            tx.conn.execute(
                """INSERT INTO growthevo_growth_records
                   (owner_scope, collection, item_id, payload)
                   SELECT %s, 'customers', 'bulk_' || lpad(n::text, 5, '0'),
                          jsonb_build_object('customer_id', 'bulk_' || lpad(n::text, 5, '0'),
                                             'attributes', jsonb_build_object('cohort', 'bulk'),
                                             'consent', n %% 2 = 0, 'synthetic', false)
                   FROM generate_series(1, 2001) AS series(n)""",
                (scope,),
            )

        growth.run(scope, populate, write=True)
        service = GrowthOperations(growth, scope)
        result = service.customer_directory(query="bulk", offset=2000, limit=12)
        assert result["matched"] == 2001
        assert result["counts"]["authorized"] == 1000
        assert [x["customer_id"] for x in result["items"]] == ["bulk_02001"]
        assert service.profile("bulk_02001")["behavior_features"]["events_30d"] == 0
    finally:
        store.close()


def test_behavior_segments_share_profile_preview_and_execution_gates(monkeypatch):
    from datetime import timedelta
    from growthevo.web import growth_ops
    from growthevo.web.growth_schemas import SegmentInput
    from pydantic import ValidationError

    now = datetime(2026, 1, 10, tzinfo=timezone.utc)
    monkeypatch.setattr(growth_ops, "_now", lambda: now)
    service = GrowthOperations(_FakeStore(), "test")
    customer = "behavior_customer"
    service.create("customers", customer, {
        "customer_id": customer, "attributes": {"plan": "pro"}, "consent": True,
    })
    service.create("customers", "behavior_other", {
        "customer_id": "behavior_other", "attributes": {"plan": "basic"}, "consent": True,
    })
    rule = SegmentInput(segment_id="recent_purchase", name="Recent purchase",
                        equals={"plan": "pro"}, behavior={
                            "event_name": "purchase", "window_days": 7,
                            "operator": "at_least", "count": 1,
                        })
    service.create("segments", rule.segment_id, rule.model_dump(mode="json"))
    zero = SegmentInput(segment_id="no_purchase", name="No purchase", behavior={
        "event_name": "purchase", "window_days": 7, "operator": "at_most", "count": 0,
    })
    service.create("segments", zero.segment_id, zero.model_dump(mode="json"))
    with pytest.raises(ValidationError):
        SegmentInput(segment_id="empty_rule", name="Empty rule")
    with pytest.raises(ValidationError):
        SegmentInput(segment_id="invalid_rule", name="Invalid rule", behavior={
            "event_name": "purchase", "window_days": 91, "operator": "at_least", "count": 1,
        })
    initial = service.profile(customer)
    assert initial["behavior_tags"] == ["no_recorded_activity"]
    assert "no_purchase" in initial["segments"]
    assert service.segment_preview("recent_purchase")["size"] == 0

    service.create("creatives", "behavior_creative", {
        "creative_id": "behavior_creative", "channel": "email",
        "title": "Welcome", "body": "Hello",
    })
    service.create_journey({
        "journey_id": "behavior_journey", "name": "Recent purchase",
        "trigger_event": "purchase", "segment_id": "recent_purchase",
        "steps": [{"channel": "email", "creative_id": "behavior_creative",
                   "offer_id": None, "delay_seconds": 0}],
    })
    service.activate_journey("behavior_journey")
    # Historical ingestion updates the snapshot, but does not enroll a journey.
    assert service.ingest_event({
        **_event("old_purchase", customer, "purchase"),
        "occurred_at": (now - timedelta(days=8)).isoformat(),
    })["new_enrollments"] == 0
    assert service.segment_preview("recent_purchase")["size"] == 0
    assert service.ingest_event({
        **_event("future_purchase", customer, "purchase"),
        "occurred_at": (now + timedelta(days=90)).isoformat(),
    })["new_enrollments"] == 0
    assert service.segment_preview("recent_purchase")["size"] == 0
    assert service.ingest_event(_event("fresh_purchase", customer, "purchase"))[
        "new_enrollments"
    ] == 1
    assert service.segment_preview("recent_purchase")["customer_ids"] == [customer]
    profile = service.profile(customer)
    assert "recent_purchase" in profile["segments"]
    assert "no_purchase" not in profile["segments"]
    assert set(profile["behavior_tags"]) == {"active_7d", "purchased_30d"}
    # A rule can expire between enrollment and dispatch. Recheck, do not send.
    now += timedelta(days=8)
    assert service.segment_preview("recent_purchase")["size"] == 0
    assert "recent_purchase" not in service.profile(customer)["segments"]
    assert service.process_due()["processed"][0]["status"] == "suppressed"
    assert service.list("deliveries") == []
    now += timedelta(days=24)
    assert "inactive_30d" in service.profile(customer)["behavior_tags"]


def test_observed_rfm_currency_completeness_and_value_audiences(monkeypatch):
    from datetime import timedelta
    from pydantic import ValidationError
    from growthevo.web import growth_ops
    from growthevo.web.growth_schemas import SegmentInput

    now = datetime(2026, 1, 10, tzinfo=timezone.utc)
    monkeypatch.setattr(growth_ops, "_now", lambda: now)
    service = GrowthOperations(_FakeStore(), "test")
    customer = "rfm_customer"
    service.create("customers", customer, {
        "customer_id": customer, "attributes": {}, "consent": True,
    })

    def event(key, days, properties):
        return service.ingest_event({
            **_event(key, customer, "purchase"),
            "occurred_at": (now - timedelta(days=days)).isoformat(),
            "properties": properties,
        })

    def segment(key, metric, operator, threshold, currency=None):
        rule = SegmentInput(segment_id=key, name=key, value_rule={
            "metric": metric, "operator": operator,
            "threshold": threshold, "currency": currency,
        })
        service.create("segments", key, rule.model_dump(mode="json"))

    segment("rfm_spend", "recorded_amount_90d", "at_least", 0.3, "USD")
    segment("rfm_low_spend", "recorded_amount_90d", "at_most", 100, "USD")
    segment("rfm_repeat", "purchase_events_90d", "at_least", 2)
    segment("rfm_recent", "recency_days", "at_most", 7)
    segment("rfm_other_currency", "recorded_amount_90d", "at_most", 100, "JPY")
    with pytest.raises(ValidationError):
        SegmentInput(segment_id="bad_currency", name="Bad", value_rule={
            "metric": "recorded_amount_90d", "operator": "at_least", "threshold": 1,
        })
    with pytest.raises(ValidationError):
        SegmentInput(segment_id="bad_frequency", name="Bad", value_rule={
            "metric": "purchase_events_90d", "operator": "at_least", "threshold": 1.5,
        })

    initial = service.profile(customer)
    assert initial["value_features"]["recency_days"] is None
    assert initial["value_features"]["lifecycle"] == "no_recorded_purchase"
    assert initial["segments"] == []
    event("rfm_old", 91, {"amount": 10000, "currency": "USD"})
    assert service.profile(customer)["value_features"]["lifecycle"] == "no_purchase_90d"
    event("rfm_future", -2, {"amount": 10000, "currency": "USD"})
    event("rfm_usd_one", 1, {"amount": 0.1, "currency": "USD"})
    assert service.profile(customer)["value_features"]["lifecycle"] == "single_purchase_90d"
    event("rfm_usd_two", 2, {"amount": 0.2, "currency": "USD"})
    event("rfm_twd", 3, {"amount": 100, "currency": "TWD"})
    profile = service.profile(customer)
    value = profile["value_features"]
    assert value["purchase_events_90d"] == 3
    assert value["recency_days"] == 1
    assert value["lifecycle"] == "repeat_purchase_90d"
    assert value["amount_status"] == "complete"
    assert value["recorded_amounts_90d"] == [
        {"currency": "TWD", "amount": "100"}, {"currency": "USD", "amount": "0.3"},
    ]
    assert set(profile["segments"]) == {"rfm_spend", "rfm_low_spend", "rfm_repeat", "rfm_recent"}
    assert service.segment_preview("rfm_spend")["customer_ids"] == [customer]
    event("rfm_missing", 4, {"amount": 20})
    event("rfm_boolean", 5, {"amount": True, "currency": "USD"})
    event("rfm_negative", 6, {"amount": -1, "currency": "USD"})
    event("rfm_string", 7, {"amount": "20", "currency": "USD"})
    value = service.profile(customer)["value_features"]
    assert value["amount_status"] == "partial"
    assert value["amount_records_90d"] == 3
    assert value["missing_amount_records_90d"] == 4
    assert service.segment_preview("rfm_spend")["size"] == 0
    assert service.segment_preview("rfm_low_spend")["size"] == 0
    assert service.segment_preview("rfm_repeat")["size"] == 1
    now += timedelta(days=100)
    assert service.profile(customer)["value_features"]["lifecycle"] == "no_purchase_90d"
    assert service.segment_preview("rfm_repeat")["size"] == 0


def test_identity_binding_resolution_and_versioned_features(monkeypatch):
    from datetime import timedelta
    from growthevo.web import growth_ops
    from growthevo.web.growth_store import GrowthMissing

    now = datetime(2026, 1, 10, tzinfo=timezone.utc)
    monkeypatch.setattr(growth_ops, "_now", lambda: now)
    fake = _FakeStore()
    service = GrowthOperations(fake, "test")
    for customer in ("identity_customer", "identity_other"):
        service.create("customers", customer, {
            "customer_id": customer, "attributes": {}, "consent": False,
        })
    key = "device_opaque_123"
    binding = service.bind_identity("identity_customer", "web_device", key)
    assert key not in str(binding)
    assert binding["status"] == "active"
    assert service.bind_identity("identity_customer", "web_device", key) == binding
    assert service.resolve_identity("web_device", key) == binding
    with pytest.raises(GrowthConflict):
        service.bind_identity("identity_other", "web_device", key)
    with pytest.raises(GrowthMissing):
        service.revoke_identity("identity_other", binding["binding_id"])
    assert service.bind_identity("identity_other", "crm_customer", key)["customer_id"] == "identity_other"
    payload = {"event_id": "identity_purchase", "name": "purchase",
               "properties": {"amount": 25, "currency": "USD"}, "occurred_at": None}
    with pytest.raises(GrowthConflict, match="predates"):
        service.ingest_identity_event("web_device", key, {
            **payload, "occurred_at": (now - timedelta(days=1)).isoformat(),
        })
    result = service.ingest_identity_event("web_device", key, payload)
    assert result["event"]["customer_id"] == "identity_customer"
    assert result["event"]["identity_binding_id"] == binding["binding_id"]
    assert result["new_enrollments"] == 0
    assert service.ingest_identity_event("web_device", key, payload)["deduplicated"]
    with pytest.raises(GrowthConflict):
        service.ingest_identity_event("crm_customer", key, payload)
    profile = service.profile("identity_customer")
    snapshot = service.feature_snapshot("identity_customer")
    assert snapshot["feature_version"] == "observed-v1"
    assert profile["value_features"] == snapshot["value_features"]
    assert profile["behavior_features"] == snapshot["behavior_features"]
    assert snapshot["value_features"]["purchase_events_90d"] == 1
    assert profile["customer"]["consent"] is False
    assert len(profile["identities"]) == 1
    assert service.profile("identity_other")["events"] == []
    assert service.revoke_identity("identity_customer", binding["binding_id"])["status"] == "revoked"
    with pytest.raises(GrowthMissing):
        service.resolve_identity("web_device", key)
    with pytest.raises(GrowthMissing):
        service.ingest_identity_event("web_device", key, payload)
    with pytest.raises(GrowthConflict):
        service.bind_identity("identity_customer", "web_device", key)
    assert len(service.profile("identity_customer")["events"]) == 1
    fake.seed()
    with pytest.raises(GrowthConflict, match="synthetic"):
        service.bind_identity("demo_customer_01", "web_device", "device_synthetic")


def test_identity_postgres_scope_and_concurrent_binding():
    database_url = os.getenv("GROWTHEVO_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("requires PostgreSQL in persistence CI")
    from concurrent.futures import ThreadPoolExecutor
    from growthevo.web.persistence import PostgresStore
    from growthevo.web.growth_store import GrowthMissing

    store = PostgresStore(database_url, seed_reference=False)
    scope = "identity-scope-" + uuid4().hex
    try:
        service = GrowthOperations(GrowthStore(store), scope)
        other_scope = GrowthOperations(GrowthStore(store), scope + "-other")
        for ops in (service, other_scope):
            for customer in ("identity_a", "identity_b"):
                ops.create("customers", customer, {
                    "customer_id": customer, "attributes": {}, "consent": False,
                })

        def bind(customer):
            try:
                return service.bind_identity(customer, "app_device", "shared_opaque_123")
            except GrowthConflict:
                return None

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(bind, ("identity_a", "identity_b")))
        active = [row for row in results if row is not None]
        assert len(active) == 1
        with pytest.raises(GrowthMissing):
            other_scope.resolve_identity("app_device", "shared_opaque_123")
        separate = other_scope.bind_identity("identity_b", "app_device", "shared_opaque_123")
        assert separate["binding_id"] != active[0]["binding_id"]
        assert service.resolve_identity("app_device", "shared_opaque_123") == active[0]
    finally:
        store.close()


def test_audience_insights_suppress_small_groups_and_separate_origins(monkeypatch):
    from growthevo.web import growth_ops
    now = datetime(2026, 1, 10, tzinfo=timezone.utc)
    monkeypatch.setattr(growth_ops, "_now", lambda: now)
    fake = _FakeStore()
    service = GrowthOperations(fake, "test")
    for index in range(20):
        key = f"insight_customer_{index:02d}"
        service.create("customers", key, {
            "customer_id": key, "attributes": {"cohort": "small" if index < 4 else "large"},
            "consent": index < 10,
        })
        if index < 10:
            service.ingest_event(_event(f"insight_login_{index:02d}", key, "login"))
        if index < 4:
            service.ingest_event(_event(f"insight_purchase_{index:02d}", key, "purchase"))
    fake.seed()
    service.create("segments", "small_cohort", {
        "segment_id": "small_cohort", "name": "Small", "equals": {"cohort": "small"},
    })
    result = service.audience_insights(None, "observed")
    assert result["status"] == "ok"
    assert result["cohort_size_band"] == [20, 29]
    assert result["metrics"]["authorized"] == [50, 60]
    assert result["metrics"]["active_7d"] == [50, 60]
    assert result["metrics"]["purchase_90d"] is None
    assert result["metrics"]["repeat_purchase_90d"] is None
    assert "insight_customer" not in str(result)
    small = service.audience_insights("small_cohort", "observed")
    assert small["status"] == "insufficient_cohort"
    assert small["metrics"] is None
    assert "cohort_size_band" not in small
    assert service.audience_insights(None, "synthetic")["source"] == "synthetic"


def test_paired_contrast_uses_logged_propensities_and_frozen_strata():
    from datetime import timedelta
    from growthevo.web.growth_personalization import ContextualPersonalizer

    fake = _FakeStore()
    service = ContextualPersonalizer(fake, "test")
    start = datetime.now(timezone.utc) - timedelta(days=10)
    for index in range(80):
        key = f"contrast_req_{index:02d}"
        customer = f"contrast_customer_{index:02d}"
        action = "free_shipping" if index < 40 else "NO_TREATMENT"
        fake.records[("personalizations", key)] = {
            "request_id": key, "decision_id": key, "customer_id": customer,
            "action_id": action, "action_distribution": {"free_shipping": .5, "NO_TREATMENT": .5},
            "propensity": .5, "synthetic": False, "placement": "checkout",
            "created_at": start.isoformat(),
            "feature_context": {"version": "observed-v1", "as_of": start.isoformat(),
                                "purchase_stratum": "no_purchase_90d"},
        }
        fake.records[("personalization_exposures", key)] = {
            "request_id": key, "decision_id": key, "customer_id": customer,
            "action_id": action, "surface": "checkout", "occurred_at": start.isoformat(),
            "synthetic": False,
        }
        if index < 20 or 40 <= index < 50:
            fake.records[("events", key)] = {
                "event_id": key, "customer_id": customer, "name": "purchase",
                "occurred_at": (start + timedelta(days=1)).isoformat(), "synthetic": False,
            }
    result = service.contrast_evidence("free_shipping", "checkout", stratum="no_purchase_90d")
    assert result["status"] == "diagnostic_only"
    assert result["target_ess"] == 40 and result["control_ess"] == 40
    assert result["estimate"]["target_ips_rate"] == pytest.approx(.5)
    assert result["estimate"]["control_ips_rate"] == pytest.approx(.25)
    assert result["estimate"]["difference_pp"] == pytest.approx(25)
    assert result["estimate"]["approximate_95_interval_pp"][0] < 25
    assert result["causal_claim"] is False and result["promotion_allowed"] is False
    assert service.contrast_evidence("free_shipping", "checkout", stratum="repeat_purchase_90d")["estimate"] is None
    assert service.contrast_evidence("free_shipping", "other_surface")["estimate"] is None
    assert service.contrast_evidence("free_shipping", "checkout", synthetic=True)["estimate"] is None
    row = fake.records[("personalizations", "contrast_req_00")]
    old = row.pop("feature_context")
    result = service.contrast_evidence("free_shipping", "checkout", stratum="no_purchase_90d")
    assert result["missing_feature_context_units"] == 1
    assert result["matured_supported_units"] == 79
    row["feature_context"] = old
    row["feature_context"]["as_of"] = (start + timedelta(seconds=1)).isoformat()
    with pytest.raises(GrowthConflict, match="postdates"):
        service.contrast_evidence("free_shipping", "checkout", stratum="no_purchase_90d")
    row["feature_context"]["as_of"] = start.isoformat()
    row["action_distribution"] = {"free_shipping": .01, "NO_TREATMENT": .99}
    row["propensity"] = .01
    result = service.contrast_evidence("free_shipping", "checkout")
    assert result["status"] == "insufficient_overlap" and result["estimate"] is None
    assert result["weak_overlap_units"] == 1
    row["action_distribution"] = {"free_shipping": .5, "NO_TREATMENT": .4}
    row["propensity"] = .5
    with pytest.raises(GrowthConflict, match="invalid logged"):
        service.contrast_evidence("free_shipping", "checkout")


def test_shadow_uplift_uses_existing_dr_learner_and_independent_time_holdout():
    from datetime import timedelta
    from growthevo.web.growth_uplift import ShadowUpliftEvaluator

    fake = _FakeStore()
    now = datetime.now(timezone.utc)
    training_at = now - timedelta(days=40)
    holdout_at = now - timedelta(days=10)
    strata = ("no_purchase_90d", "single_purchase_90d", "repeat_purchase_90d")
    for split, per_arm, at in (("train", 28, training_at), ("held", 12, holdout_at)):
        for index, stratum in enumerate(strata):
            for treatment in (False, True):
                action = "free_shipping" if treatment else "NO_TREATMENT"
                for number in range(per_arm):
                    key = f"{split}_{index}_{int(treatment)}_{number:02d}"
                    fake.records[("personalizations", key)] = {
                        "request_id": key, "decision_id": key, "customer_id": key,
                        "placement": "shadow_test", "synthetic": False,
                        "created_at": at.isoformat(), "action_id": action,
                        "propensity": .5, "action_distribution": {"free_shipping": .5, "NO_TREATMENT": .5},
                        "feature_context": {"version": "observed-v1", "as_of": at.isoformat(),
                                            "purchase_stratum": stratum},
                        "exposure_confirmed": False,
                    }
                    successes = (3 if treatment else 1) if index == 0 else (
                        (1 if treatment else 3) if index == 1 else 2)
                    if number % 4 < successes:
                        occurred = (at + timedelta(days=1)).isoformat()
                        fake.records[("events", key)] = {
                            "event_id": key, "customer_id": key, "name": "purchase",
                            "occurred_at": occurred, "ingested_at": occurred, "synthetic": False,
                        }
    service = ShadowUpliftEvaluator(fake, "test")
    result = service.evaluate("free_shipping", "shadow_test")
    assert result["status"] == "shadow_diagnostic_only", result
    assert result["training_units"] == 168
    assert result["holdout_units"] == 72
    assert result["embargo_units"] == 0
    assert result["causal_claim"] is False and result["promotion_allowed"] is False
    assert [row["shadow_action_id"] for row in result["strata"]] == [
        "free_shipping", "NO_TREATMENT", "NO_TREATMENT",
    ]
    assert result["estimate"]["difference_pp"] == pytest.approx(100 / 6)
    assert result["estimate"]["shadow_treatment_fraction"] == pytest.approx(1 / 3)
    assert "train_0_" not in str(result) and "held_0_" not in str(result)
    assert result["evaluation_fingerprint"] == service.evaluate("free_shipping", "shadow_test")["evaluation_fingerprint"]

    # Held-out outcomes must not alter the model's fixed shadow choices.
    for (kind, key) in list(fake.records):
        if kind == "events" and key.startswith("held_"):
            del fake.records[(kind, key)]
    changed = service.evaluate("free_shipping", "shadow_test")
    assert changed["strata"] == result["strata"]
    assert changed["estimate"]["difference_pp"] == 0
    assert changed["evaluation_fingerprint"] != result["evaluation_fingerprint"]

    # Late backfills are not allowed to leak into historical training labels.
    key = "train_0_1_03"
    fake.records[("events", key)] = {
        "event_id": key, "customer_id": key, "name": "purchase", "synthetic": False,
        "occurred_at": (training_at + timedelta(days=1)).isoformat(),
        "ingested_at": now.isoformat(),
    }
    late = service.evaluate("free_shipping", "shadow_test")
    assert late["excluded"]["late_outcome_events"] == 1
    assert late["strata"] == result["strata"]
    del fake.records[("events", key)]["ingested_at"]
    blocked = service.evaluate("free_shipping", "shadow_test")
    assert blocked["status"] == "missing_outcome_provenance" and blocked["estimate"] is None

    del fake.records[("events", key)]
    decision = fake.records[("personalizations", key)]
    decision["action_distribution"] = {"free_shipping": .01, "NO_TREATMENT": .99}
    decision["propensity"] = .01
    blocked = service.evaluate("free_shipping", "shadow_test")
    assert blocked["status"] == "insufficient_overlap" and blocked["estimate"] is None
    assert service.evaluate("free_shipping", "other_placement")["estimate"] is None
    assert service.evaluate("free_shipping", "shadow_test", synthetic=True)["estimate"] is None


def test_shadow_registry_archives_server_report_and_enforces_review_lifecycle(monkeypatch):
    from growthevo.web.growth_policy_registry import ShadowPolicyRegistry
    from growthevo.web.growth_store import GrowthMissing
    from growthevo.web.growth_uplift import ShadowUpliftEvaluator

    fake = _FakeStore()
    registry = ShadowPolicyRegistry(fake, "test")
    empty = registry.register("version_empty", "free_shipping", "checkout")
    assert empty["status"] == "pending_review"
    assert empty["report"]["status"] == "insufficient_evidence"
    assert empty["revision"] == 0
    assert empty["promotion_allowed"] is False
    assert empty["serving_enabled"] is False
    assert empty["model_artifact_available"] is False
    with pytest.raises(GrowthConflict, match="insufficient evidence"):
        registry.review("version_empty", "acknowledge", "Reviewed report", 0)
    assert registry.register("version_empty", "free_shipping", "checkout") == empty
    with pytest.raises(GrowthConflict, match="reused"):
        registry.register("version_empty", "coupon_10", "checkout")
    with pytest.raises(GrowthMissing):
        registry.detail("unknown_version")
    rejected = registry.review("version_empty", "reject", "Insufficient evidence", 0)
    assert rejected["status"] == "rejected"
    assert rejected["revision"] == 1
    assert rejected["report"] == empty["report"]
    assert rejected["report_digest"] == empty["report_digest"]
    with pytest.raises(GrowthConflict, match="revision"):
        registry.review("version_empty", "withdraw", "Stale reviewer", 0)
    withdrawn = registry.review("version_empty", "withdraw", "Archive version", 1)
    assert withdrawn["status"] == "withdrawn"
    assert [event["action"] for event in withdrawn["history"]] == ["registered", "reject", "withdraw"]
    with pytest.raises(GrowthConflict, match="cannot be reopened"):
        registry.review("version_empty", "withdraw", "Repeat withdrawal", 2)

    def evaluated(self, target_action_id, placement, *, synthetic=False, transaction=None):
        assert transaction is not None
        return {
            "status": "shadow_diagnostic_only", "source": "synthetic" if synthetic else "observed",
            "target_action_id": target_action_id, "placement": placement,
            "model_version": "binary-dr-shadow-v1", "estimate": {"difference_pp": 5.0},
            "causal_claim": False, "promotion_allowed": False,
        }

    monkeypatch.setattr(ShadowUpliftEvaluator, "evaluate", evaluated)
    success = registry.register("version_success", "free_shipping", "checkout")
    acknowledged = registry.review("version_success", "acknowledge", "Reviewed diagnostic", 0)
    assert acknowledged["status"] == "reviewed_diagnostic"
    assert acknowledged["serving_enabled"] is False
    assert acknowledged["report_digest"] == success["report_digest"]
    registry.register("version_synthetic", "free_shipping", "checkout", synthetic=True)
    assert registry.list()["total"] == 2
    assert registry.list(limit=1)["total"] == 2
    assert registry.list(allow_synthetic=True)["total"] == 3
    with pytest.raises(GrowthMissing):
        registry.detail("version_synthetic")
    fake.records[("shadow_policy_versions", "version_success")]["report"]["estimate"]["difference_pp"] = 500
    with pytest.raises(GrowthConflict, match="digest mismatch"):
        registry.detail("version_success")


def test_prospective_shadow_comparison_freezes_rules_and_common_future_data(monkeypatch):
    from datetime import timedelta
    from growthevo.web import growth_policy_comparison as comparison_module
    from growthevo.web.growth_policy_comparison import ShadowPolicyComparison
    from growthevo.web.growth_policy_registry import ShadowPolicyRegistry
    from growthevo.web.growth_uplift import ShadowUpliftEvaluator

    fake = _FakeStore()
    now = datetime(2026, 2, 1, tzinfo=timezone.utc)
    monkeypatch.setattr(comparison_module, "_now", lambda: now)
    choices = ["NO_TREATMENT"] * 3

    def evaluated(self, target_action_id, placement, *, synthetic=False, transaction=None):
        return {
            "status": "shadow_diagnostic_only", "source": "synthetic" if synthetic else "observed",
            "target_action_id": target_action_id, "placement": placement,
            "model_version": "binary-dr-shadow-v1", "feature_version": "observed-v1",
            "strata": [{"stratum": s, "shadow_action_id": a}
                       for s, a in zip(("no_purchase_90d", "single_purchase_90d", "repeat_purchase_90d"),
                                       choices, strict=True)],
            "estimate": {"difference_pp": 5}, "causal_claim": False, "promotion_allowed": False,
        }

    monkeypatch.setattr(ShadowUpliftEvaluator, "evaluate", evaluated)
    registry = ShadowPolicyRegistry(fake, "test")
    registry.register("baseline_version", "free_shipping", "checkout")
    registry.review("baseline_version", "acknowledge", "Reviewed baseline", 0)
    choices[0] = "free_shipping"
    registry.register("candidate_version", "free_shipping", "checkout")
    service = ShadowPolicyComparison(fake, "test")
    with pytest.raises(GrowthConflict, match="reviewed diagnostics"):
        service.create("comparison_test", "baseline_version", "candidate_version")
    registry.review("candidate_version", "acknowledge", "Reviewed candidate", 0)
    plan = service.create("comparison_test", "baseline_version", "candidate_version")
    assert plan["status"] == "collecting" and plan["report"] is None
    assert service.create("comparison_test", "baseline_version", "candidate_version") == plan
    assert service.list()["total"] == 1
    assert service.list(status="collecting", origin="observed")["total"] == 1
    assert service.list(status="finalized")["total"] == 0
    assert service.list(origin="synthetic", allow_synthetic=True)["total"] == 0
    with pytest.raises(GrowthConflict, match="not matured"):
        service.finalize("comparison_test")
    with pytest.raises(GrowthConflict, match="reused"):
        service.create("comparison_test", "candidate_version", "baseline_version")
    start = now
    for i in range(40):
        key = f"forward_{i:02d}"
        action = "free_shipping" if i < 20 else "NO_TREATMENT"
        at = start + timedelta(days=1)
        fake.records[("personalizations", key)] = {
            "request_id": key, "decision_id": key, "customer_id": key,
            "placement": "checkout", "synthetic": False, "created_at": at.isoformat(),
            "action_id": action, "propensity": .5,
            "action_distribution": {"free_shipping": .5, "NO_TREATMENT": .5},
            "feature_context": {"version": "observed-v1", "as_of": at.isoformat(),
                                "purchase_stratum": "no_purchase_90d"},
        }
        if i < 12 or 20 <= i < 24:
            timestamp = (at + timedelta(days=1)).isoformat()
            fake.records[("events", key)] = {"event_id": key, "customer_id": key, "name": "purchase",
                                           "occurred_at": timestamp, "ingested_at": timestamp, "synthetic": False}
    prior = dict(fake.records[("personalizations", "forward_00")],
                 customer_id="prior_customer", request_id="prior_before", decision_id="prior_before",
                 created_at=(start - timedelta(days=1)).isoformat())
    fake.records[("personalizations", "prior_before")] = prior
    fake.records[("personalizations", "prior_after")] = dict(prior, request_id="prior_after",
        decision_id="prior_after", created_at=(start + timedelta(days=2)).isoformat())
    now += timedelta(days=37)
    result = service.finalize("comparison_test")
    assert result["status"] == "finalized"
    assert service.list(status="finalized", origin="observed")["items"] == [result]
    assert service.list(status="collecting")["total"] == 0
    report = result["report"]
    assert report["status"] == "diagnostic_only", report
    assert report["eligible_units"] == 40
    assert report["excluded"]["prior_customer"] == 1
    assert report["estimate"]["difference_pp"] == pytest.approx(40)
    assert report["estimate"]["nominal_cost_difference_per_assignment"] > 0
    assert result["promotion_allowed"] is False and result["serving_enabled"] is False
    assert "forward_00" not in str(result)
    assert service.finalize("comparison_test") == result
    assert service.detail("comparison_test") == result
    assert result["plan_digest"] == plan["plan_digest"]
    fake.records[("shadow_comparisons", "comparison_test")]["report"]["eligible_units"] = 999
    with pytest.raises(GrowthConflict, match="report digest"):
        service.detail("comparison_test")


def test_growth_evolution_mines_frozen_evidence_without_serving_or_operator_mutation():
    from growthevo.web.growth_policy_evolution import GrowthPolicyEvolution
    from growthevo.web.growth_policy_registry import _digest
    from growthevo.web.growth_store import GrowthMissing

    fake = _FakeStore()
    plan = {"synthetic": False, "target_action_id": "free_shipping", "placement": "checkout",
            "minimum_units": 40, "minimum_arm_units": 10, "minimum_ess": 10,
            "minimum_disagreement_arm_units": 10}
    report = {"status": "insufficient_integrity_or_overlap", "eligible_units": 4,
              "treatment_units": 2, "control_units": 2, "champion_ess": 2, "challenger_ess": 2,
              "disagreement_treatment_units": 2, "disagreement_control_units": 2,
              "excluded": {"weak_overlap": 2, "missing_outcome_ingestion_time": 1,
                           "missing_feature_context": 1, "late_outcome_events": 1},
              "estimate": None}
    record = {"comparison_id": "cmp_evolution", "plan": plan, "plan_digest": _digest(plan),
              "status": "collecting", "report": None, "report_digest": None}
    fake.records[("shadow_comparisons", "cmp_evolution")] = record
    service = GrowthPolicyEvolution(fake, "test")
    with pytest.raises(GrowthConflict, match="finalized"):
        service.analyze("cmp_evolution")
    with pytest.raises(GrowthMissing):
        service.analyze("missing_comparison")
    record.update(status="finalized", report=report, report_digest=_digest(report))
    candidate = service.analyze("cmp_evolution")
    assert candidate["status"] == "pending_review"
    assert candidate["proposal"]["source_report_digest"] == record["report_digest"]
    assert {f["code"] for f in candidate["proposal"]["findings"]} == {
        "outcome_provenance", "weak_overlap", "missing_features", "late_outcomes",
        "sample_support", "disagreement_support",
    }
    assert service.analyze("cmp_evolution") == candidate
    assert service.list()["total"] == 1
    with pytest.raises(GrowthConflict):
        service.review(candidate["candidate_id"], "dismiss", "stale review", 1)
    reviewed = service.review(candidate["candidate_id"], "accept_for_investigation", "Audit data before next comparison", 0)
    assert reviewed["status"] == "investigation_requested"
    assert reviewed["promotion_allowed"] is False and reviewed["serving_enabled"] is False
    assert reviewed["proposal_digest"] == candidate["proposal_digest"]
    assert reviewed["revision"] == 1
    assert service.detail(candidate["candidate_id"]) == reviewed
    with pytest.raises(GrowthConflict):
        service.review(candidate["candidate_id"], "dismiss", "already reviewed", 0)
    assert fake.records[("shadow_comparisons", "cmp_evolution")] == record
    assert set(k[0] for k in fake.records) == {"shadow_comparisons", "growth_evolution_candidates"}
    synthetic = dict(plan, synthetic=True)
    fake.records[("shadow_comparisons", "cmp_synthetic")] = dict(record, plan=synthetic,
        plan_digest=_digest(synthetic), comparison_id="cmp_synthetic")
    with pytest.raises(GrowthMissing):
        service.analyze("cmp_synthetic")
    fake.records[("growth_evolution_candidates", candidate["candidate_id"])]["proposal"]["eligible_units"] = 999
    with pytest.raises(GrowthConflict, match="digest mismatch"):
        service.detail(candidate["candidate_id"])


def test_growth_evolution_positive_diagnostic_still_requires_independent_validation():
    from growthevo.web.growth_policy_evolution import _findings

    plan = {"minimum_units": 40, "minimum_arm_units": 10, "minimum_ess": 10,
            "minimum_disagreement_arm_units": 10}
    report = {"status": "diagnostic_only", "eligible_units": 100,
              "treatment_units": 50, "control_units": 50, "champion_ess": 50, "challenger_ess": 50,
              "disagreement_treatment_units": 30, "disagreement_control_units": 30,
              "excluded": {}, "estimate": {"approximate_95_interval_pp": [2, 20],
                                           "nominal_cost_difference_per_assignment": 8}}
    assert {f["code"] for f in _findings(plan, report)} == {
        "positive_diagnostic_unverified", "higher_nominal_cost",
    }
    report["estimate"]["approximate_95_interval_pp"] = [-3, 10]
    assert _findings(plan, report)[0]["code"] == "uncertain_diagnostic"
    report["estimate"]["approximate_95_interval_pp"] = [-20, -3]
    assert _findings(plan, report)[0]["code"] == "unfavorable_diagnostic"


def test_activity_series_utc_calendar_buckets_exclude_future_and_other_origin():
    from growthevo.web.growth_ops import _feature_snapshot
    now = datetime(2026, 1, 15, 12, tzinfo=timezone.utc)
    customer = {"customer_id": "test_profile", "synthetic": False}
    events = [
        {"name": "purchase", "occurred_at": "2026-01-15T00:05:00+00:00", "synthetic": False},
        {"name": "visit", "occurred_at": "2026-01-14T23:59:00+00:00", "synthetic": False},
        {"name": "purchase", "occurred_at": "2026-01-15T12:01:00+00:00", "synthetic": False},
        {"name": "purchase", "occurred_at": "2026-01-15T00:05:00+00:00", "synthetic": True},
        {"name": "visit", "occurred_at": "2026-01-01T23:59:00+00:00", "synthetic": False},
    ]
    daily = _feature_snapshot(customer, events, now)["activity_series"]
    assert len(daily) == 14
    assert daily[0]["date"] == "2026-01-02"
    assert daily[-2] == {"date": "2026-01-14", "events": 1, "purchases": 0}
    assert daily[-1] == {"date": "2026-01-15", "events": 1, "purchases": 1}
    assert sum(row["events"] for row in daily) == 2
