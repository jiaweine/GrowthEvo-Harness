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
        path = f"/api/agent/runs/{run_id}"
        for suffix in ("", "/events"):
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
