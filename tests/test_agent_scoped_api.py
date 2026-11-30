from __future__ import annotations

import json
import os

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient
from growthevo.llm.provider_pool import ProviderFailoverClient, ProviderRoute
from test_agent_operating_system import finish, step
from test_product_oidc_auth import _auth, _key, _token, ISSUER, JWKS_URL, AUDIENCE


@pytest.fixture
def authenticated_factory(monkeypatch):
    from growthevo.web import app as web_app, auth as auth_module
    private, jwk = _key("journal-test")
    monkeypatch.setenv("GROWTHEVO_MODE", "api")
    monkeypatch.setenv("GROWTHEVO_AUTH_ISSUER", ISSUER)
    monkeypatch.setenv("GROWTHEVO_AUTH_JWKS_URL", JWKS_URL)
    monkeypatch.setenv("GROWTHEVO_AUTH_AUDIENCE", AUDIENCE)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture-secret")
    monkeypatch.setenv("GROWTHEVO_OPENAI_MODEL", "fixture-model")
    monkeypatch.setattr(auth_module, "OidcJwksAuthenticator", lambda **kwargs: _auth(jwk))
    models = []

    class Model:
        provider_name, model = "fixture", "fixture-model"

        def __init__(self):
            self.contexts = []

        def generate(self, **kwargs):
            raise AssertionError("only async calls expected")

        async def agenerate(self, **kwargs):
            context = json.loads(kwargs["user"])
            self.contexts.append(context)
            count = len(context["previous_steps"])
            if count == 0:
                return step("workspace.read", {"section": "campaigns"})
            if count == 1:
                return step("page.navigate", {"route": "campaignStudio"})
            return finish("界面已打开")

        async def aclose(self):
            pass

    def pool():
        model = Model()
        models.append(model)
        return ProviderFailoverClient([ProviderRoute("fixture", model)])

    monkeypatch.setattr(web_app, "build_provider_pool_from_env", pool)
    alice = {"Authorization": "Bearer " + _token(private, "journal-test", sub="journal-alice")}
    bob = {"Authorization": "Bearer " + _token(private, "journal-test", sub="journal-bob")}
    return web_app.create_app, alice, bob, models


def test_authenticated_execution_never_uses_caller_selected_scopes(authenticated_factory):
    create_app, alice, bob, models = authenticated_factory
    with TestClient(create_app()) as client:
        result = client.post("/api/agent/run", headers=alice, json={"goal": "打开活动设计界面"}).json()
        run_id = result["run_id"]
        assert result["status"] == "awaiting_ui_confirmation"
        assert len(models[0].contexts) == 2
        assert client.get("/api/harness/runs", headers=alice).json()[0]["run_id"] == run_id
        assert client.get("/api/harness/runs", headers=bob).json() == []
        directory = client.get("/api/agent/runs?limit=1", headers=alice).json()
        assert directory["limit"] == 1
        assert directory["items"][0]["run_id"] == run_id
        assert directory["items"][0]["status"] == "awaiting_ui_confirmation"
        assert directory["items"][0]["resumable"] is True
        assert directory["items"][0]["tool_calls"] == 2
        assert directory["items"][0]["started_at"] <= directory["items"][0]["updated_at"]
        assert set(directory["items"][0]) == {"run_id", "status", "tool_calls", "durability",
                                              "resumable", "has_draft_write", "started_at", "updated_at"}
        assert result["ui_confirmation_token"] not in json.dumps(directory)
        progress = client.get(f"/api/agent/runs/{run_id}/progress", headers=alice).json()
        assert progress["status"] == "awaiting_ui_confirmation"
        assert progress["tool_calls"] == 2
        assert progress["event_count"] > 0
        assert result["ui_confirmation_token"] not in json.dumps(progress)
        assert "private" not in progress and "ui_confirmation_token" not in progress
        assert client.get("/api/agent/runs", headers=bob).json()["items"] == []
        assert client.get("/api/agent/runs").status_code == 401
        assert client.get("/api/agent/runs?limit=101", headers=alice).status_code == 422
        assert client.get("/api/agent/runs?limit=0", headers=alice).status_code == 422
        path = f"/api/agent/runs/{run_id}"
        for suffix in ("", "/events", "/progress"):
            assert client.get(path + suffix, headers=bob).status_code == 404
        for suffix in ("/resume", "/cancel"):
            assert client.post(path + suffix, headers=bob, json={}).status_code == 404
        assert client.post(path + "/ui-confirmation", headers=bob, json={
            "token": result["ui_confirmation_token"], "receipts": [{"step_index": 1, "status": "confirmed"}]
        }).status_code == 404
        assert client.get("/api/harness/runs", headers={**bob, "X-Tenant-Id": "journal-alice"}).json() == []
        assert client.get("/api/harness/runs").status_code == 401
        duplicate = [("Authorization", alice["Authorization"]), ("Authorization", bob["Authorization"])]
        assert client.get("/api/harness/runs", headers=duplicate).status_code == 401
        assert client.post(path + "/cancel", headers=alice).json()["status"] == "cancelled"
        assert "ui_confirmation_token" not in client.get(path, headers=alice).json()
        assert client.post(path + "/resume", headers=alice, json={}).json()["status"] == "cancelled"
        assert client.get("/api/agent/runs?limit=1", headers=alice).json()["items"][0]["status"] == "cancelled"
        assert len(models[0].contexts) == 2


def test_postgres_api_restores_checkpoint_and_browser_token_after_app_restart(authenticated_factory, monkeypatch):
    url = os.getenv("GROWTHEVO_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("GROWTHEVO_TEST_DATABASE_URL is required for restart recovery")
    create_app, alice, bob, models = authenticated_factory
    monkeypatch.setenv("GROWTHEVO_DATABASE_URL", url)
    with TestClient(create_app()) as before:
        result = before.post("/api/agent/run", headers=alice, json={"goal": "重启后继续打开活动设计界面"}).json()
        run_id = result["run_id"]
        assert result["durability"] == "postgresql"
        assert result["status"] == "awaiting_ui_confirmation"
    with TestClient(create_app()) as after:
        detail = after.get(f"/api/agent/runs/{run_id}", headers=alice).json()
        assert detail["ui_confirmation_token"] == result["ui_confirmation_token"]
        history = after.get("/api/agent/runs?limit=100", headers=alice).json()
        assert history["durability"] == "postgresql"
        assert any(row["run_id"] == run_id and row["resumable"] for row in history["items"])
        assert all(row["run_id"] != run_id for row in after.get("/api/agent/runs", headers=bob).json()["items"])
        confirmation = after.post(f"/api/agent/runs/{run_id}/ui-confirmation", headers=alice, json={
            "token": detail["ui_confirmation_token"], "receipts": [{"step_index": 1, "status": "confirmed"}]
        })
        assert confirmation.json()["status"] == "ui_confirmed"
        resumed = after.post(f"/api/agent/runs/{run_id}/resume", headers=alice, json={}).json()
        assert resumed["status"] == "completed"
        assert resumed["tool_calls"] == 2
        assert len(models[-1].contexts) == 1
        assert '"browser_confirmation": "confirmed"' in models[-1].contexts[0]["previous_steps"][-1]["feedback"]
        assert after.get(f"/api/agent/runs/{run_id}", headers=bob).status_code == 404


def test_agent_audience_tools_use_authenticated_scope_and_redacted_feedback(authenticated_factory, monkeypatch):
    from uuid import uuid4

    url = os.getenv("GROWTHEVO_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("requires PostgreSQL")
    create_app, alice, bob, models = authenticated_factory
    monkeypatch.setenv("GROWTHEVO_DATABASE_URL", url)
    prefix = "audience_" + uuid4().hex[:12]
    segment = prefix + "_segment"
    with TestClient(create_app()) as client:
        for index in range(12):
            response = client.post("/api/growth/customers", headers=alice, json={
                "customer_id": prefix + f"_{index:02d}",
                "attributes": {"cohort": prefix, "private": "never-export-this"},
                "consent": index < 6,
            })
            assert response.status_code == 201, response.text
        for headers in (alice, bob):
            response = client.post("/api/growth/segments", headers=headers, json={
                "segment_id": segment, "name": "Private cohort", "equals": {"cohort": prefix},
            })
            assert response.status_code == 201, response.text
        assert "growth.audience_insights" in {
            item["name"] for item in client.get("/api/agent/tools", headers=alice).json()
        }

        model = models[-1]

        async def audience_model(**kwargs):
            context = json.loads(kwargs["user"])
            model.contexts.append(context)
            if not context["previous_steps"]:
                return step("growth.audience_insights", {"segment_id": segment, "origin": "observed"})
            return finish("Reviewed observed audience")

        monkeypatch.setattr(model, "agenerate", audience_model)
        for headers, expected in ((alice, "ok"), (bob, "insufficient_cohort")):
            response = client.post("/api/agent/run", headers=headers, json={"goal": "分析已保存的人群"})
            assert response.status_code == 200, response.text
            assert response.json()["status"] == "completed", response.text
            raw = model.contexts[-1]["previous_steps"][-1]["feedback"]
            feedback = json.loads(raw)
            assert feedback["status"] == expected
            assert "never-export-this" not in raw and prefix not in raw
            if expected == "ok":
                assert feedback["cohort_size_band"] == [10, 19]
                assert feedback["metrics"]["authorized"] == [50, 60]
            else:
                assert feedback["metrics"] is None


def test_shadow_registry_scope_and_review_conflict(authenticated_factory, monkeypatch):
    from uuid import uuid4

    url = os.getenv("GROWTHEVO_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("requires PostgreSQL")
    create_app, alice, bob, _ = authenticated_factory
    monkeypatch.setenv("GROWTHEVO_DATABASE_URL", url)
    version = "shadow_" + uuid4().hex
    path = "/api/growth/personalization/shadow-versions"
    with TestClient(create_app()) as client:
        response = client.post(path, headers=alice, json={
            "version_id": version, "target_action_id": "free_shipping", "placement": version,
        })
        assert response.status_code == 201, response.text
        report = response.json()
        assert report["report"]["status"] == "insufficient_evidence"
        assert client.get(path + "/" + version, headers=bob).status_code == 404
        review = {"expected_revision": 0, "action": "reject", "reason": "No sufficient evidence"}
        assert client.post(path + "/" + version + "/review", headers=bob, json=review).status_code == 404
        assert version not in {row["version_id"] for row in client.get(path, headers=bob).json()["items"]}
        reviewed = client.post(path + "/" + version + "/review", headers=alice, json=review)
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["report_digest"] == report["report_digest"]
        assert client.post(path + "/" + version + "/review", headers=alice, json=review).status_code == 409
        assert client.get(path + "/" + version, headers=alice).json()["serving_enabled"] is False


def test_shadow_comparison_api_rejects_unreviewed_and_foreign_versions(authenticated_factory, monkeypatch):
    from uuid import uuid4

    url = os.getenv("GROWTHEVO_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("requires PostgreSQL")
    create_app, alice, bob, _ = authenticated_factory
    monkeypatch.setenv("GROWTHEVO_DATABASE_URL", url)
    prefix = "cmp_" + uuid4().hex[:12]
    versions = "/api/growth/personalization/shadow-versions"
    comparisons = "/api/growth/personalization/shadow-comparisons"
    with TestClient(create_app()) as client:
        for version in (prefix + "_base", prefix + "_candidate"):
            response = client.post(versions, headers=alice, json={
                "version_id": version, "target_action_id": "free_shipping", "placement": prefix,
            })
            assert response.status_code == 201, response.text
        payload = {"comparison_id": prefix, "champion_version": prefix + "_base",
                   "challenger_version": prefix + "_candidate"}
        assert client.post(comparisons, headers=alice, json=payload).status_code == 409
        assert client.post(comparisons, headers=bob, json=payload).status_code == 404
        assert client.get(comparisons + "/" + prefix, headers=alice).status_code == 404
        assert client.post(comparisons + "/" + prefix + "/finalize", headers=bob).status_code == 404


def test_growth_evolution_api_keeps_growth_and_operator_candidates_separate(authenticated_factory, monkeypatch):
    from datetime import datetime, timedelta, timezone
    from uuid import uuid4
    from growthevo.web import growth_policy_comparison as comparison_module
    from growthevo.web.growth_uplift import ShadowUpliftEvaluator

    url = os.getenv("GROWTHEVO_TEST_DATABASE_URL", "").strip()
    if not url:
        pytest.skip("requires PostgreSQL")
    create_app, alice, bob, _ = authenticated_factory
    monkeypatch.setenv("GROWTHEVO_DATABASE_URL", url)
    prefix = "evo_" + uuid4().hex[:12]
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(comparison_module, "_now", lambda: now)
    action = "NO_TREATMENT"

    def evaluated(self, target_action_id, placement, *, synthetic=False, transaction=None):
        return {"status": "shadow_diagnostic_only", "source": "observed",
                "target_action_id": target_action_id, "placement": placement,
                "model_version": "binary-dr-shadow-v1", "feature_version": "observed-v1",
                "strata": [{"stratum": s, "shadow_action_id": action if i == 0 else "NO_TREATMENT"}
                           for i, s in enumerate(("no_purchase_90d", "single_purchase_90d", "repeat_purchase_90d"))],
                "estimate": {"difference_pp": 1}, "causal_claim": False, "promotion_allowed": False}
    monkeypatch.setattr(ShadowUpliftEvaluator, "evaluate", evaluated)
    versions = "/api/growth/personalization/shadow-versions"
    comparisons = "/api/growth/personalization/shadow-comparisons"
    candidates = "/api/growth/evolution/candidates"
    analyze = "/api/growth/evolution/analyze"
    with TestClient(create_app()) as client:
        initial_operator = client.get("/api/evolution/candidates", headers=alice).json()
        initial_policy = client.get("/api/evolution/policy", headers=alice).json()
        for suffix in ("_base", "_candidate"):
            version = prefix + suffix
            if suffix == "_candidate":
                action = "free_shipping"
            response = client.post(versions, headers=alice, json={
                "version_id": version, "target_action_id": "free_shipping", "placement": prefix,
            })
            assert response.status_code == 201, response.text
            response = client.post(versions + "/" + version + "/review", headers=alice, json={
                "action": "acknowledge", "reason": "Reviewed test diagnostic", "expected_revision": 0,
            })
            assert response.status_code == 200, response.text
        response = client.post(comparisons, headers=alice, json={
            "comparison_id": prefix, "champion_version": prefix + "_base",
            "challenger_version": prefix + "_candidate",
        })
        assert response.status_code == 201, response.text
        assert client.post(analyze, headers=alice, json={"comparison_id": prefix}).status_code == 409
        query = "?status=finalized&origin=observed"
        assert prefix not in {r["comparison_id"] for r in client.get(comparisons + query, headers=alice).json()["items"]}
        now += timedelta(days=37)
        response = client.post(comparisons + "/" + prefix + "/finalize", headers=alice)
        assert response.status_code == 200, response.text
        assert response.json()["report"]["status"] == "insufficient_evidence"
        assert prefix in {r["comparison_id"] for r in client.get(comparisons + query, headers=alice).json()["items"]}
        assert prefix not in {r["comparison_id"] for r in client.get(comparisons + query, headers=bob).json()["items"]}
        assert client.get(comparisons + "?status=invalid", headers=alice).status_code == 422
        assert client.post(analyze, headers=bob, json={"comparison_id": prefix}).status_code == 404
        result = client.post(analyze, headers=alice, json={"comparison_id": prefix})
        assert result.status_code == 201, result.text
        candidate = result.json()
        assert candidate["proposal"]["source_report_digest"] == response.json()["report_digest"]
        candidate_path = candidates + "/" + candidate["candidate_id"]
        assert client.get(candidate_path, headers=bob).status_code == 404
        review = {"action": "accept_for_investigation", "reason": "Investigate sample support", "expected_revision": 0}
        assert client.post(candidate_path + "/review", headers=bob, json=review).status_code == 404
        result = client.post(candidate_path + "/review", headers=alice, json=review)
        assert result.status_code == 200, result.text
        assert result.json()["status"] == "investigation_requested"
        assert client.post(candidate_path + "/review", headers=alice, json=review).status_code == 409
        assert client.get("/api/evolution/candidates", headers=alice).json() == initial_operator
        assert client.get("/api/evolution/policy", headers=alice).json() == initial_policy


def test_agent_request_correlation_cannot_overwrite_or_authorize_another_scope(authenticated_factory):
    create_app, alice, bob, models = authenticated_factory
    with TestClient(create_app()) as client:
        assert client.post("/api/agent/request-id").status_code == 401
        issued = client.post("/api/agent/request-id", headers=alice)
        assert issued.status_code == 200
        request_id = issued.json()["request_id"]
        assert len(request_id) == 32
        path = "/api/agent/runs/op_" + request_id
        assert client.get(path + "/progress", headers=alice).status_code == 404
        assert client.post("/api/agent/run", headers=alice,
                           json={"goal": "检查任务", "request_id": "../invalid"}).status_code == 422
        first = client.post("/api/agent/run", headers=alice,
                            json={"goal": "检查活动", "request_id": request_id})
        assert first.status_code == 200
        assert first.json()["run_id"] == "op_" + request_id
        assert client.get(path + "/progress", headers=bob).status_code == 404
        repeated = client.post("/api/agent/run", headers=alice, json={
            "goal": "不同的目标", "request_id": request_id, "allow_draft_writes": True
        })
        assert repeated.status_code == 409
        assert len(models[0].contexts) == 2
        assert client.get(path, headers=alice).json() == first.json()
        assert client.post(path + "/cancel", headers=alice).json()["status"] == "cancelled"
        assert client.get(path + "/progress", headers=alice).json()["status"] == "cancelled"
