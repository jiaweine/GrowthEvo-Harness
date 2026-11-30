# GrowthEvo Product Surface

GrowthEvo turns the research harness into a runnable growth operating system without weakening the causal, audit, safety, or evidence boundaries already present in the repository.

## Product principles

- **Incrementality first.** Opportunities, experiments, campaigns, and realtime decisions distinguish observed behavior from causal lift.
- **NO_TREATMENT is a first-class action.** Doing nothing is always allowed when evidence, consent, frequency, budget, or context quality is insufficient.
- **Stable identities, not numbered generations.** Public routes, action IDs, policies, agents, and harnesses use semantic stable identifiers. Product evolution is represented by evidence and state transitions rather than numbered release labels.
- **Evidence before execution.** High-impact actions pass explicit support, uncertainty, guardrail, approval, Shadow, and Canary boundaries.
- **No fake production state.** Demo mode may use synthetic fixtures; API/production mode fails visibly when the backend is unavailable.

## Implemented surface

- Responsive Growth OS with KPI cockpit, Opportunity Map, Campaign Studio, Experiment Center, Execution Center, approvals, Agent Harness, Evolution Lab, data plane, and realtime decision console.
- Task-first Agent OS workspace: controlled first-party execution, explicit consent, browser receipts, persisted checkpoints, and a separate strategy-planning mode for typed claims (`FACT / ESTIMATE / HYPOTHESIS / IDEA`) and structured artifacts.
- Stable FastAPI contract under `/api/*`.
- Reference decision boundary with Action Registry validation, consent/frequency/budget/context-freshness guards, request-bound idempotency, and behavior-propensity logging.
- Installable PWA and responsive phone layout.
- Expo / React Native companion for Agent OS, Customer 360, KPI, campaigns and evidence-aware approvals. Web and native clients share the same authenticated task API; native browser-dependent actions require an actual Web receipt.
- GitHub Pages demo mode and strict API mode using the same Web product surface.

The realtime endpoint is intentionally identified as `reference-contract`. It validates product semantics and audit contracts but does **not** replace the repository's locked CATE/OPE/Safe-PI policy stack.

## Live API vs reference fixtures

In `MODE=api`, these workbenches read the backend directly:

- Opportunity Map → `/api/opportunities`
- Experiment Center → `/api/experiments`
- Realtime Decision → `/api/actions`, `/api/decisions/recent`, `/api/decide`
- Agent Harness → `/api/harness/runs`
- Governance / Approval → `/api/approvals` and approval decisions
- Evolution Lab → `/api/evolution/candidates`

Remaining design-only workbenches are visibly labelled `Reference UI Fixture` in API mode. They are not represented as current server state.

Strict API mode never silently replaces an outage with synthetic data. `/api/ready` is probed at runtime, and an unavailable backend renders an explicit error state.

## Architecture

```text
Desktop Web / PWA                 Expo Mobile
        \                            /
         +---------- /api/* --------+
                     |
                 FastAPI
                     |
       +-------------+--------------+
       |             |              |
   Agent Plane   Product State  Decision Boundary
   typed plan     reference     registry + guards
       |                            |
       +-------- Causal Harness ----+
                 CATE / OPE /
                 Safe PI / Evidence
```

Without a database, reference product state is per-app and bounded. With PostgreSQL configured, business state and scoped Agent checkpoints, idempotent effects, and evolution records use the existing shared persistence layer. A failed configured database is not silently replaced by memory.

## Decision contract

`POST /api/decide` returns a decision ID, chosen action, behavior propensity, complete action distribution, stable policy identity, evidence tier, expiry, guardrail snapshot, and audit reasons.

The reference policy uses stable hash bucketing to sample from the exact distribution it logs. Therefore a non-fallback response maintains:

```text
propensity == action_distribution[action_id]
sum(action_distribution) ~= 1
```

Guardrail fallbacks return a one-hot `NO_TREATMENT: 1.0` distribution. Unknown candidate action IDs fail validation. Explicitly empty candidate input remains conservative and results in `NO_TREATMENT` only. Reusing one idempotency key with a materially different request returns HTTP 409.

Stable Action Registry IDs include `NO_TREATMENT`, `free_shipping`, `coupon_10`, `push_reminder`, and `email_guide`. They describe meaning rather than release generation.

## Governance and state semantics

- Approval first decision is atomic.
- Repeating the same approval decision is idempotent.
- Attempting a different decision after finalization returns HTTP 409 instead of overwriting audit history.
- Campaign draft reference state and decision/idempotency caches are bounded.
- Independent in-memory `create_app()` instances do not share mutable state; configured PostgreSQL instances share persisted business and scoped Agent records.
- API responses are not browser-cacheable.
- Production business APIs fail closed until production readiness is satisfied.
- Agent, Harness, and Policy are represented by stable semantic IDs in product state and audit views.

## Production boundary

`GROWTHEVO_MODE=production` requires both active durable persistence and active authentication/identity. Configuration variables alone do not count as active adapters. The runtime remains not-ready until configured persistence and identity adapters have actually initialized; production mode does not fall back to demo state.

## PWA and transport behavior

- The service worker never intercepts API or cross-origin requests.
- Navigations may fall back to the precached shell only when the network fails.
- Stable-named shell assets use network-first behavior while online.
- Remote GitHub Pages API bases must use HTTPS; cleartext HTTP is accepted only for loopback development.
- API request bodies are limited to 1 MB based on actual bytes received, not only `Content-Length`.

## Mobile

The Expo client uses a committed `package-lock.json`; CI installs with `npm ci` for deterministic dependency resolution. The API client validates the configured URL, applies a timeout, preserves upstream cancellation, and surfaces API errors.

On a real device, configure a LAN-accessible API because `127.0.0.1` points to the device itself:

```bash
cd apps/mobile
npm ci
EXPO_PUBLIC_GROWTHEVO_API=http://YOUR-LAN-IP:8765 npm start
```

## Stable API

```http
GET  /api/health
GET  /api/ready
GET  /api/system/runtime
GET  /api/system/connectors
GET  /api/dashboard
GET  /api/opportunities
GET  /api/campaigns
POST /api/campaigns/draft
GET  /api/experiments
GET  /api/approvals
POST /api/approvals/{id}/decision
GET  /api/harness/runs
GET  /api/evolution/candidates
POST /api/agent/plan
POST /api/agent/request-id
POST /api/agent/run
GET  /api/agent/runs
GET  /api/agent/runs/{run_id}
GET  /api/agent/runs/{run_id}/progress
GET  /api/agent/runs/{run_id}/events
POST /api/agent/runs/{run_id}/resume
POST /api/agent/runs/{run_id}/cancel
POST /api/agent/runs/{run_id}/ui-confirmation
GET  /api/actions
POST /api/decide
GET  /api/decisions/recent
```

## Scientific boundary

Existing GrowthEvo cross-fitted CATE, safe policy improvement, OPE, conformal/locked evidence, holdout, and canary modules remain authoritative. Durable side effects should be executed through deterministic workflow/state-machine boundaries rather than a one-shot model request.

The evolution path remains controlled: candidate memory/prompt/skill/tool-routing changes pass replay, evaluation, shadow, and canary before promotion. Improvements replace behavior under the same stable product identity instead of creating public numbered generations.

## Run

```bash
pip install -e '.[web]'
growthevo-web
# http://127.0.0.1:8765
# http://127.0.0.1:8765/api/docs
```

For deployment details and production gates, see `docs/deployment_architecture.md`. For load/soak methodology, see `docs/performance_testing.md`.


## PostgreSQL growth operations workbench

The **数据驱动运营** workspace (route `#growthOps`) requires a configured PostgreSQL-backed API. It never replaces an unavailable database with demo fixtures.

| Workflow | API |
|---|---|
| Create customer, merge attributes, change consent, inspect profile | POST /api/growth/customers; POST /api/growth/customers/{id}/update; GET /api/growth/customers/{id} |
| Define and preview an equality-based segment | POST /api/growth/segments; GET /api/growth/segments/{id}/preview |
| Create creative and offer | POST /api/growth/creatives; POST /api/growth/offers |
| Compose 1–8 journey steps, activate and stop | POST /api/growth/journeys; POST /api/growth/journeys/{id}/activate; POST /api/growth/journeys/{id}/stop |
| Record an event, process due jobs, inspect queue | POST /api/growth/events; POST /api/growth/journeys/process; GET /api/growth/journeys/jobs |
| Create a two-arm experiment, read report | POST /api/growth/experiments; GET /api/growth/experiments/{id}/report |
| Inspect offline policy evidence | GET /api/growth/personalization/offline-evidence |

Creation forms refresh from the backend after successful writes. Customer attributes and segment predicates accept scalar JSON. Journey creative selection determines the channel; synthetic creatives and offers cannot be selected for a business journey. Marketing consent defaults to false. The personalization budget and frequency defaults are zero, and exposure confirmation requires the operator to select the decision and explicitly attest to an actual exposure. An operator assertion is not an independent provider receipt.

The UI intentionally does not expose privileged delivery-submission or receipt credentials. Queued tasks are not delivered messages. Experiment reports are observational, and offline evidence cannot override the established promotion authority. Experiment creation currently supports two arms; the API supports more. No delete or edit API is invented for immutable entities. Native Agent OS and Customer 360 are connected to the shared API; complex growth-operations orchestration remains desktop-first.

Browser acceptance is wired into Product Persistence CI: create a customer, segment, creative, offer, journey and experiment through forms; activate, ingest an event, process a task, verify persisted queued status, stop the journey and verify suppression; revoke consent and verify the persisted profile.
