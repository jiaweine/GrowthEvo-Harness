"""API endpoints for real PostgreSQL-backed growth operations."""
from __future__ import annotations

from hmac import compare_digest
import os
from typing import Any, Literal

from fastapi import APIRouter, Header, HTTPException, Query, Request

from growthevo.agent_os.journal import principal_scope

from .growth_channels import ChannelConfigurationError, ChannelWebhook
from .growth_ops import GrowthOperations
from .growth_demo import customer_demo_operations, customer_demo_snapshot
from .growth_personalization import ContextualPersonalizer
from .growth_uplift import ShadowUpliftEvaluator
from .growth_policy_registry import ShadowPolicyRegistry
from .growth_policy_comparison import ShadowPolicyComparison
from .growth_policy_evolution import GrowthPolicyEvolution
from .growth_schemas import (
    CreativeInput, CustomerInput, CustomerUpdate, DeliveryReceiptInput, EventInput,
    ExperimentInput, ExposureInput, JourneyInput, OfferInput, ProcessDueInput,
    PersonalizationInput, PersonalizationExposureInput,
    SegmentInput, IdentityInput, IdentityEventInput, ShadowVersionInput, ShadowReviewInput, ShadowComparisonInput,
    GrowthEvolutionAnalyzeInput, GrowthEvolutionReviewInput,
)
from .growth_store import GrowthStore


def growth_router(store: GrowthStore | None, *, production: bool,
                  seed_demo: bool, demo_preview: bool = False) -> APIRouter:
    router = APIRouter(prefix="/api/growth", tags=["growth-operations"])

    preview = customer_demo_operations() if demo_preview and not production else None

    def read_customer_context(request: Request) -> GrowthOperations:
        return preview if preview is not None else context(request)

    def context(request: Request) -> GrowthOperations:
        if preview is not None:
            raise HTTPException(status_code=503, detail="Customer demo is read-only; configure API mode and PostgreSQL")
        if store is None:
            raise HTTPException(
                status_code=503,
                detail="Growth operations require configured PostgreSQL persistence",
            )
        claims = getattr(request.state, "auth_claims", None)
        if production and claims is None:
            raise HTTPException(status_code=401, detail="verified identity required")
        scope = principal_scope(claims) if claims is not None else "local-development"
        if seed_demo:
            store.ensure_demo(scope)
        return GrowthOperations(store, scope)

    @router.get("/overview")
    def overview(request: Request) -> dict[str, Any]:
        return context(request).overview()

    @router.get("/demo-snapshot")
    def demo_snapshot() -> dict[str, Any]:
        if preview is None:
            raise HTTPException(status_code=404, detail="Demo preview not enabled")
        return customer_demo_snapshot(preview)

    @router.get("/customer-directory")
    def customer_directory(request: Request, q: str = Query(default="", max_length=160),
                           origin: Literal["all", "observed", "synthetic"] = "all",
                           consent: bool | None = None,
                           offset: int = Query(default=0, ge=0, le=1000000),
                           limit: int = Query(default=12, ge=1, le=100)) -> dict[str, Any]:
        result = read_customer_context(request).customer_directory(
            query=q.strip(), origin=origin, consent=consent, offset=offset, limit=limit,
        )
        return {**result, "read_only": preview is not None}

    @router.get("/customers")
    def customers(request: Request) -> list[dict[str, Any]]:
        return context(request).list("customers")

    @router.post("/customers", status_code=201)
    def create_customer(value: CustomerInput, request: Request) -> dict[str, Any]:
        return context(request).create("customers", value.customer_id, value.model_dump(mode="json"))

    @router.post("/customers/{customer_id}/update")
    def update_customer(customer_id: str, value: CustomerUpdate,
                        request: Request) -> dict[str, Any]:
        return context(request).update_customer(customer_id, value.model_dump(mode="json"))

    @router.get("/customers/{customer_id}")
    def profile(customer_id: str, request: Request) -> dict[str, Any]:
        return read_customer_context(request).profile(customer_id)

    @router.get("/customers/{customer_id}/features")
    def customer_features(customer_id: str, request: Request) -> dict[str, Any]:
        return read_customer_context(request).feature_snapshot(customer_id)

    @router.post("/customers/{customer_id}/identities", status_code=201)
    def bind_identity(customer_id: str, value: IdentityInput,
                      request: Request) -> dict[str, Any]:
        return context(request).bind_identity(customer_id, value.namespace, value.external_id)

    @router.post("/customers/{customer_id}/identities/{binding_id}/revoke")
    def revoke_identity(customer_id: str, binding_id: str, request: Request) -> dict[str, Any]:
        return context(request).revoke_identity(customer_id, binding_id)

    @router.post("/identities/resolve")
    def resolve_identity(value: IdentityInput, request: Request) -> dict[str, Any]:
        return context(request).resolve_identity(value.namespace, value.external_id)

    @router.post("/events/by-identity", status_code=201)
    def ingest_identity_event(value: IdentityEventInput, request: Request) -> dict[str, Any]:
        data = value.model_dump(mode="json", exclude={"namespace", "external_id"})
        return context(request).ingest_identity_event(value.namespace, value.external_id, data)

    @router.get("/events")
    def events(request: Request) -> list[dict[str, Any]]:
        return context(request).list("events")

    @router.post("/events", status_code=201)
    def ingest(value: EventInput, request: Request) -> dict[str, Any]:
        return context(request).ingest_event(value.model_dump(mode="json"))

    @router.get("/segments")
    def segments(request: Request) -> list[dict[str, Any]]:
        return read_customer_context(request).list("segments")

    @router.post("/segments", status_code=201)
    def create_segment(value: SegmentInput, request: Request) -> dict[str, Any]:
        return context(request).create("segments", value.segment_id, value.model_dump(mode="json"))

    @router.get("/segments/{segment_id}/preview")
    def segment_preview(segment_id: str, request: Request) -> dict[str, Any]:
        return context(request).segment_preview(segment_id)

    @router.get("/creatives")
    def creatives(request: Request) -> list[dict[str, Any]]:
        return context(request).list("creatives")

    @router.post("/creatives", status_code=201)
    def create_creative(value: CreativeInput, request: Request) -> dict[str, Any]:
        return context(request).create("creatives", value.creative_id, value.model_dump(mode="json"))

    @router.get("/offers")
    def offers(request: Request) -> list[dict[str, Any]]:
        return context(request).list("offers")

    @router.post("/offers", status_code=201)
    def create_offer(value: OfferInput, request: Request) -> dict[str, Any]:
        return context(request).create("offers", value.offer_id, value.model_dump(mode="json"))

    def personalizer(request: Request) -> ContextualPersonalizer:
        operations = context(request)
        return ContextualPersonalizer(operations.store, operations.scope)

    @router.post("/personalization/decide", status_code=201)
    def personalized_decision(value: PersonalizationInput,
                              request: Request) -> dict[str, Any]:
        # A logged decision alone is not a customer exposure or a channel send.
        return personalizer(request).decide(value.model_dump(mode="json"))

    @router.post("/personalization/{request_id}/exposure", status_code=201)
    def confirm_personalization_exposure(
        request_id: str, value: PersonalizationExposureInput, request: Request,
    ) -> dict[str, Any]:
        return personalizer(request).confirm_exposure(request_id, value.surface)

    @router.get("/personalization/metrics")
    def personalization_metrics(request: Request) -> dict[str, Any]:
        return personalizer(request).metrics()

    @router.get("/personalization/offline-evidence")
    def offline_policy_evidence(
        request: Request, target_action_id: str = "NO_TREATMENT",
        synthetic: bool = False,
    ) -> dict[str, Any]:
        if production and synthetic:
            raise HTTPException(status_code=403, detail="synthetic evidence unavailable in production")
        return personalizer(request).offline_evidence(
            target_action_id, synthetic=synthetic,
        )

    @router.get("/personalization/contrast-evidence")
    def contrast_policy_evidence(
        request: Request, target_action_id: str,
        placement: str = Query(default="growth_workspace", min_length=2, max_length=100),
        stratum: Literal["all", "no_purchase_90d", "single_purchase_90d", "repeat_purchase_90d"] = "all",
        synthetic: bool = False,
    ) -> dict[str, Any]:
        if production and synthetic:
            raise HTTPException(status_code=403, detail="synthetic evidence unavailable in production")
        return personalizer(request).contrast_evidence(
            target_action_id, placement, stratum=stratum, synthetic=synthetic,
        )

    @router.get("/personalization/shadow-uplift")
    def shadow_uplift(
        request: Request, target_action_id: str,
        placement: str = Query(default="growth_workspace", min_length=2, max_length=100),
        synthetic: bool = False,
    ) -> dict[str, Any]:
        if production and synthetic:
            raise HTTPException(status_code=403, detail="synthetic evidence unavailable in production")
        operations = context(request)
        return ShadowUpliftEvaluator(operations.store, operations.scope).evaluate(
            target_action_id, placement, synthetic=synthetic,
        )

    def shadow_registry(request: Request) -> ShadowPolicyRegistry:
        operations = context(request)
        return ShadowPolicyRegistry(operations.store, operations.scope)

    @router.get("/personalization/shadow-versions")
    def shadow_versions(request: Request, offset: int = Query(default=0, ge=0, le=2000),
                        limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        return shadow_registry(request).list(offset=offset, limit=limit, allow_synthetic=not production)

    @router.post("/personalization/shadow-versions", status_code=201)
    def register_shadow_version(value: ShadowVersionInput, request: Request) -> dict[str, Any]:
        if production and value.synthetic:
            raise HTTPException(status_code=403, detail="synthetic evidence unavailable in production")
        return shadow_registry(request).register(**value.model_dump(mode="json"))

    @router.get("/personalization/shadow-versions/{version_id}")
    def shadow_version(version_id: str, request: Request) -> dict[str, Any]:
        return shadow_registry(request).detail(version_id, allow_synthetic=not production)

    @router.post("/personalization/shadow-versions/{version_id}/review")
    def review_shadow_version(version_id: str, value: ShadowReviewInput,
                              request: Request) -> dict[str, Any]:
        return shadow_registry(request).review(
            version_id, **value.model_dump(mode="json"), allow_synthetic=not production)

    def shadow_comparison(request: Request) -> ShadowPolicyComparison:
        operations = context(request)
        return ShadowPolicyComparison(operations.store, operations.scope)

    @router.get("/personalization/shadow-comparisons")
    def shadow_comparisons(request: Request, offset: int = Query(default=0, ge=0, le=2000),
                           limit: int = Query(default=20, ge=1, le=100),
                           status: Literal["all", "collecting", "finalized"] = "all",
                           origin: Literal["all", "observed", "synthetic"] = "all") -> dict[str, Any]:
        return shadow_comparison(request).list(offset=offset, limit=limit, allow_synthetic=not production,
                                               status=status, origin=origin)

    @router.post("/personalization/shadow-comparisons", status_code=201)
    def create_shadow_comparison(value: ShadowComparisonInput, request: Request) -> dict[str, Any]:
        return shadow_comparison(request).create(**value.model_dump(mode="json"),
                                                allow_synthetic=not production)

    @router.get("/personalization/shadow-comparisons/{comparison_id}")
    def read_shadow_comparison(comparison_id: str, request: Request) -> dict[str, Any]:
        return shadow_comparison(request).detail(comparison_id, allow_synthetic=not production)

    @router.post("/personalization/shadow-comparisons/{comparison_id}/finalize")
    def finalize_shadow_comparison(comparison_id: str, request: Request) -> dict[str, Any]:
        return shadow_comparison(request).finalize(comparison_id, allow_synthetic=not production)

    def growth_evolution(request: Request) -> GrowthPolicyEvolution:
        operations = context(request)
        return GrowthPolicyEvolution(operations.store, operations.scope)

    @router.get("/evolution/candidates")
    def growth_evolution_candidates(request: Request, offset: int = Query(default=0, ge=0, le=2000),
                                    limit: int = Query(default=20, ge=1, le=100)) -> dict[str, Any]:
        return growth_evolution(request).list(offset=offset, limit=limit)

    @router.post("/evolution/analyze", status_code=201)
    def analyze_growth_comparison(value: GrowthEvolutionAnalyzeInput, request: Request) -> dict[str, Any]:
        return growth_evolution(request).analyze(value.comparison_id)

    @router.get("/evolution/candidates/{candidate_id}")
    def growth_evolution_detail(candidate_id: str, request: Request) -> dict[str, Any]:
        return growth_evolution(request).detail(candidate_id)

    @router.post("/evolution/candidates/{candidate_id}/review")
    def growth_evolution_review(candidate_id: str, value: GrowthEvolutionReviewInput,
                                request: Request) -> dict[str, Any]:
        return growth_evolution(request).review(candidate_id, **value.model_dump(mode="json"))

    @router.get("/experiments")
    def experiments(request: Request) -> list[dict[str, Any]]:
        return context(request).list("experiments")

    @router.post("/experiments", status_code=201)
    def create_experiment(value: ExperimentInput, request: Request) -> dict[str, Any]:
        return context(request).create_experiment(value.model_dump(mode="json"))

    @router.post("/experiments/{experiment_id}/exposures", status_code=201)
    def experiment_exposure(experiment_id: str, value: ExposureInput,
                            request: Request) -> dict[str, Any]:
        return context(request).expose(experiment_id, value.model_dump(mode="json"))

    @router.get("/experiments/{experiment_id}/report")
    def experiment_report(experiment_id: str, request: Request) -> dict[str, Any]:
        return context(request).report(experiment_id)

    @router.get("/journeys")
    def journeys(request: Request) -> list[dict[str, Any]]:
        return context(request).list("journeys")

    @router.post("/journeys", status_code=201)
    def create_journey(value: JourneyInput, request: Request) -> dict[str, Any]:
        return context(request).create_journey(value.model_dump(mode="json"))

    @router.post("/journeys/{journey_id}/activate")
    def activate(journey_id: str, request: Request) -> dict[str, Any]:
        return context(request).activate_journey(journey_id)

    @router.post("/journeys/{journey_id}/stop")
    def stop_journey(journey_id: str, request: Request) -> dict[str, Any]:
        return context(request).stop_journey(journey_id)

    @router.get("/journeys/jobs")
    def jobs(request: Request) -> list[dict[str, Any]]:
        return context(request).list("jobs")

    @router.post("/journeys/process")
    def process_due(value: ProcessDueInput, request: Request) -> dict[str, Any]:
        return context(request).process_due(limit=value.limit)

    @router.get("/deliveries")
    def deliveries(request: Request) -> list[dict[str, Any]]:
        return context(request).list("deliveries")

    @router.post("/deliveries/{delivery_id}/submit")
    def submit(delivery_id: str, request: Request,
               channel_submit_token: str | None = Header(
                   default=None, alias="X-Channel-Submit-Token",
               )) -> dict[str, Any]:
        if not production:
            raise HTTPException(status_code=409, detail="real channel submission requires production mode")
        expected = os.getenv("GROWTHEVO_CHANNEL_SUBMIT_SECRET", "")
        if not expected or not channel_submit_token or not compare_digest(expected, channel_submit_token):
            raise HTTPException(status_code=403, detail="separate channel submission authority required")
        try:
            webhook = ChannelWebhook.from_environment()
        except ChannelConfigurationError:
            raise HTTPException(status_code=503, detail="trusted channel adapter is unavailable")
        operations = context(request)
        command = operations.reserve_external_submission(delivery_id)
        accepted = webhook.submit(command)
        return operations.finish_external_submission(
            delivery_id, accepted=accepted,
            reason="gateway accepted; awaiting independent receipt" if accepted
                   else "gateway response uncertain; reconcile before retry",
        )

    @router.post("/deliveries/{delivery_id}/receipt")
    def receipt(delivery_id: str, value: DeliveryReceiptInput, request: Request,
                channel_receipt_token: str | None = Header(
                    default=None, alias="X-Channel-Receipt-Token",
                )) -> dict[str, Any]:
        if production:
            expected = os.getenv("GROWTHEVO_CHANNEL_RECEIPT_SECRET", "")
            if not expected or not channel_receipt_token or not compare_digest(
                expected, channel_receipt_token
            ):
                raise HTTPException(status_code=403, detail="receipt authority required")
        return context(request).record_receipt(
            delivery_id, value.model_dump(mode="json"), permit_simulation=not production,
        )

    return router
