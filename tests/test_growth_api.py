"""End-to-end growth API contracts, including the real PostgreSQL path."""
from __future__ import annotations

import os
from uuid import uuid4

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient

from growthevo.web.app import create_app


def test_growth_operations_fail_closed_without_database(monkeypatch):
    monkeypatch.setenv("GROWTHEVO_MODE", "api")
    monkeypatch.delenv("GROWTHEVO_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    client = TestClient(create_app())
    response = client.get("/api/growth/overview")
    assert response.status_code == 503
    assert "PostgreSQL" in response.json()["detail"]


def test_growth_api_writes_real_postgres_and_separates_external_sends(monkeypatch):
    database_url = os.getenv("GROWTHEVO_TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("requires PostgreSQL service in Product Persistence CI")
    monkeypatch.setenv("GROWTHEVO_MODE", "api")
    monkeypatch.setenv("GROWTHEVO_DATABASE_URL", database_url)
    for key in ("GROWTHEVO_AUTH_ISSUER", "GROWTHEVO_AUTH_JWKS_URL", "GROWTHEVO_AUTH_AUDIENCE"):
        monkeypatch.delenv(key, raising=False)
    prefix = "test_" + uuid4().hex[:12]
    customer = prefix + "_user"
    segment = prefix + "_segment"
    creative = prefix + "_creative"
    journey = prefix + "_journey"
    exp = prefix + "_experiment"

    with TestClient(create_app()) as client:
        overview = client.get("/api/growth/overview")
        assert overview.status_code == 200
        assert overview.json()["backend"] == "postgresql"
        assert overview.json()["data_origin"] == "synthetic_and_observed"

        created = client.post("/api/growth/customers", json={
            "customer_id": customer,
            "attributes": {"lifecycle": "new", "region": "west"},
            "consent": True,
        })
        assert created.status_code == 201, created.text
        assert client.post("/api/growth/customers", json={
            "customer_id": customer, "attributes": {}, "consent": True,
        }).status_code == 409

        assert client.post("/api/growth/segments", json={
            "segment_id": segment, "name": "Recently joined",
            "equals": {"lifecycle": "new"},
        }).status_code == 201
        matched = client.get(f"/api/growth/segments/{segment}/preview")
        assert customer in matched.json()["customer_ids"]
        assert client.post("/api/growth/creatives", json={
            "creative_id": creative, "channel": "email",
            "title": "Welcome", "body": "Thanks for joining",
        }).status_code == 201
        assert client.post("/api/growth/journeys", json={
            "journey_id": journey, "name": "Onboarding welcome",
            "trigger_event": "signup", "segment_id": segment,
            "steps": [{"channel": "email", "creative_id": creative,
                       "offer_id": None, "delay_seconds": 0}],
        }).status_code == 201
        assert client.post(f"/api/growth/journeys/{journey}/activate").status_code == 200

        event = {"event_id": prefix + "_signup", "customer_id": customer,
                 "name": "signup"}
        ingested = client.post("/api/growth/events", json=event)
        assert ingested.status_code == 201, ingested.text
        assert ingested.json()["new_enrollments"] == 1
        assert client.post("/api/growth/events", json=event).json()["deduplicated"] is True

        processed = client.post("/api/growth/journeys/process", json={"limit": 50})
        assert processed.status_code == 200, processed.text
        queued = [d for d in client.get("/api/growth/deliveries").json()
                  if d["customer_id"] == customer]
        assert len(queued) == 1
        assert queued[0]["status"] == "queued"
        assert client.post(
            f"/api/growth/deliveries/{queued[0]['delivery_id']}/submit"
        ).status_code == 409  # No real sending from API mode.

        assert client.post("/api/growth/experiments", json={
            "experiment_id": exp, "name": "Checkout offer",
            "metric_event": "purchase", "control": "holdout",
            "variants": [{"key": "holdout", "weight": 50},
                         {"key": "offer", "weight": 50}],
            "window_days": 7,
        }).status_code == 201
        exposure = {"customer_id": customer, "request_id": prefix + "_exposure",
                    "surface": "checkout"}
        first = client.post(f"/api/growth/experiments/{exp}/exposures", json=exposure)
        assert first.status_code == 201
        again = client.post(f"/api/growth/experiments/{exp}/exposures", json=exposure)
        assert again.json() == first.json()
        assert client.post("/api/growth/events", json={
            "event_id": prefix + "_purchase", "customer_id": customer,
            "name": "purchase",
        }).status_code == 201
        report = client.get(f"/api/growth/experiments/{exp}/report")
        assert report.status_code == 200
        assert report.json()["causal_claim"] is False
        assert sum(arm["converted_customers"] for arm in report.json()["results"]) == 1
        personalized = client.post("/api/growth/personalization/decide", json={
            "customer_id": customer, "request_id": prefix + "_decision",
            "placement": "checkout", "candidate_action_ids": [
                "NO_TREATMENT", "free_shipping", "coupon_10",
            ], "consent_state": True, "frequency_remaining": 1,
            "budget_remaining": 50.0,
        })
        assert personalized.status_code == 201, personalized.text
        decision = personalized.json()
        assert decision["causal_claim"] is False
        assert decision["propensity"] == decision["action_distribution"][decision["action_id"]]
        assert sum(decision["action_distribution"].values()) == pytest.approx(1)
        impression = client.post(
            f"/api/growth/personalization/{prefix}_decision/exposure",
            json={"surface": "checkout"},
        )
        assert impression.status_code == 201, impression.text
        assert client.get("/api/growth/personalization/metrics").json()["confirmed_exposures"] >= 1

        directory = client.get("/api/growth/customer-directory", params={
            "q": prefix, "origin": "observed", "consent": True, "limit": 1,
        })
        assert directory.status_code == 200, directory.text
        page = directory.json()
        assert page["matched"] == 1
        assert page["items"][0]["customer_id"] == customer
        assert page["counts"]["total"] >= page["matched"]
        assert client.get("/api/growth/customer-directory", params={
            "q": prefix, "offset": 1, "limit": 1,
        }).json()["items"] == []
        assert client.get("/api/growth/customer-directory", params={
            "q": prefix, "origin": "synthetic",
        }).json()["matched"] == 0
        assert client.get("/api/growth/customer-directory", params={
            "q": "%_", "limit": 1,
        }).json()["matched"] == 0
        assert client.get("/api/growth/customer-directory", params={"limit": 101}).status_code == 422

        profile_response = client.get(f"/api/growth/customers/{customer}")
        assert profile_response.status_code == 200
        profile = profile_response.json()
        assert profile["behavior_features"]["events_7d"] == 2
        assert profile["behavior_features"]["purchase_events_30d"] == 1
        assert profile["behavior_features"]["causal_claim"] is False
        assert any(row["journey_id"] == journey for row in profile["jobs"])
        assert any(row["experiment_id"] == exp for row in profile["exposures"])
        assert any(row["request_id"] == prefix + "_decision" for row in profile["decisions"])
        assert any(row["request_id"] == prefix + "_decision" for row in profile["personalization_exposures"])
        for kind in ("events", "deliveries", "jobs", "exposures", "decisions", "personalization_exposures"):
            assert all(row["customer_id"] == customer for row in profile[kind])

        audit = client.get("/api/growth/personalization/offline-evidence")
        assert audit.status_code == 200
        assert audit.json()["status"] == "insufficient_evidence"
        assert audit.json()["promotion_allowed"] is False
        assert audit.json()["causal_claim"] is False
        assert client.get(
            "/api/growth/personalization/offline-evidence",
            params={"target_action_id": "unknown_action"},
        ).status_code == 409

        synthetic_purchase = client.post("/api/growth/events", json={
            "event_id": prefix + "_demo_purchase",
            "customer_id": "demo_customer_01", "name": "purchase",
        })
        assert synthetic_purchase.status_code == 201
        assert synthetic_purchase.json()["event"]["synthetic"] is True
        real_purchase = [row for row in client.get("/api/growth/events").json()
                         if row["event_id"] == prefix + "_purchase"][0]
        assert real_purchase["synthetic"] is False





def test_synthetic_offline_evidence_is_forbidden_in_production():
    from fastapi import FastAPI
    from growthevo.web.growth_api import growth_router

    standalone = FastAPI()
    standalone.include_router(growth_router(None, production=True, seed_demo=False))
    client = TestClient(standalone)
    response = client.get(
        "/api/growth/personalization/offline-evidence",
        params={"synthetic": "true"},
    )
    assert response.status_code == 403
    assert client.get("/api/growth/overview").status_code == 503


def test_explicit_demo_customer_preview_uses_shared_contract_and_is_read_only(monkeypatch):
    monkeypatch.setenv("GROWTHEVO_MODE", "demo")
    monkeypatch.delenv("GROWTHEVO_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with TestClient(create_app()) as client:
        directory = client.get("/api/growth/customer-directory").json()
        assert directory["read_only"] is True
        assert directory["counts"]["observed"] == 0
        assert directory["counts"]["synthetic"] == 12
        assert client.get("/api/growth/customer-directory?origin=observed").json()["matched"] == 0
        assert client.get("/api/growth/customer-directory?q=演示客户%2001").json()["matched"] == 1
        profile = client.get("/api/growth/customers/demo_customer_01").json()
        assert profile["customer"]["synthetic"] is True
        assert len(profile["activity_series"]) == 14
        assert sum(row["events"] for row in profile["activity_series"]) > 2
        assert all(row["purchases"] <= row["events"] for row in profile["activity_series"])
        assert profile["value_features"]["recorded_amounts_90d"] == [{"currency": "USD", "amount": "100"}]
        snapshot = client.get("/api/growth/demo-snapshot").json()
        assert snapshot["read_only"] is True
        assert len(snapshot["profiles"]) == directory["matched"]
        assert client.post("/api/growth/customers/demo_customer_01/update", json={"consent": False}).status_code == 503
        assert client.get("/api/growth/customers/demo_customer_01").json()["customer"]["consent"] is True
    monkeypatch.setenv("GROWTHEVO_MODE", "api")
    with TestClient(create_app()) as client:
        assert client.get("/api/growth/demo-snapshot").status_code == 404
        assert client.get("/api/growth/customer-directory").status_code == 503
