"""Isolated, deterministic model fixture for the real Agent OS browser/API test.

Never used by normal product startup. No external model requests or production
endpoints. The real operator, validator, journal, browser receipts and
PostgreSQL draft path remain active.
"""
from __future__ import annotations

import asyncio
import json
import os

import uvicorn
from growthevo.llm.provider_pool import ProviderFailoverClient, ProviderRoute


def main() -> None:
    if (os.getenv("GROWTHEVO_BROWSER_FIXTURE") != "1"
            or os.getenv("GROWTHEVO_MODE") != "api"
            or not os.getenv("GROWTHEVO_DATABASE_URL", "").startswith(
                "postgresql://growthevo:growthevo-ci@127.0.0.1:55432/")):
        raise RuntimeError("isolated browser fixture environment required")
    from growthevo.web import app as web_app

    class Model:
        provider_name = "browser-fixture"
        model = "deterministic-operator"

        def generate(self, **kwargs):
            raise AssertionError("async operator expected")

        async def agenerate(self, **kwargs):
            ctx = json.loads(kwargs["user"])
            goal = ctx["goal"]
            if not goal.startswith("AGENT_BROWSER_"):
                raise ValueError("only explicit test goals are accepted")
            previous = ctx["previous_steps"]
            if not previous:
                await asyncio.sleep(1.6)
                return {"kind": "tool", "tool": "workspace.read",
                        "arguments_json": '{"section":"campaigns"}', "message": ""}
            if len(previous) == 1:
                if goal.endswith("_draft"):
                    args = {"name": goal, "goal": "Test incremental profit",
                            "audience": "Synthetic fixture", "budget": 0,
                            "candidate_action_ids": ["NO_TREATMENT", "push_reminder"]}
                    return {"kind": "tool", "tool": "campaign.draft",
                            "arguments_json": json.dumps(args), "message": ""}
                return {"kind": "tool", "tool": "page.navigate",
                        "arguments_json": '{"route":"customers"}', "message": ""}
            return {"kind": "finish", "tool": "none", "arguments_json": "{}",
                    "message": "Browser fixture operation returned a recorded result."}

        async def aclose(self):
            pass

    os.environ["OPENAI_API_KEY"] = "isolated-fixture-not-a-real-key"
    os.environ["GROWTHEVO_OPENAI_MODEL"] = "deterministic-operator"
    web_app.build_provider_pool_from_env = lambda: ProviderFailoverClient(
        [ProviderRoute("browser-fixture", Model())]
    )
    uvicorn.run(web_app.create_app(), host="127.0.0.1", port=8767)


if __name__ == "__main__":
    main()
