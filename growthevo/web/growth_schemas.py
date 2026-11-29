"""Strict request contracts for data-backed growth operations."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import AwareDatetime, Field, StrictBool, field_validator, model_validator

from .schemas import RequestModel

Key = str
Channel = Literal["email", "push", "sms", "in_app"]
KEY_PATTERN = r"^[a-zA-Z0-9][a-zA-Z0-9_-]{1,79}$"


class CustomerInput(RequestModel):
    customer_id: str = Field(pattern=KEY_PATTERN)
    attributes: dict[str, str | int | float | bool] = Field(default_factory=dict, max_length=32)
    consent: StrictBool = False


class CustomerUpdate(RequestModel):
    expected_revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    attributes: dict[str, str | int | float | bool] | None = Field(
        default=None, max_length=32,
    )
    consent: StrictBool | None = None

    @model_validator(mode="after")
    def require_change(self) -> "CustomerUpdate":
        if self.attributes is None and self.consent is None:
            raise ValueError("at least one customer field must change")
        return self


class BehaviorRule(RequestModel):
    event_name: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    window_days: int = Field(ge=1, le=90)
    operator: Literal["at_least", "at_most"]
    count: int = Field(ge=0, le=2000)


class ValueRule(RequestModel):
    metric: Literal["recency_days", "purchase_events_90d", "recorded_amount_90d"]
    operator: Literal["at_least", "at_most"]
    threshold: float = Field(ge=0, le=1000000000000000, allow_inf_nan=False)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")

    @model_validator(mode="after")
    def validate_metric(self) -> "ValueRule":
        if self.metric == "recorded_amount_90d":
            if self.currency is None:
                raise ValueError("monetary rule requires explicit currency")
        elif self.currency is not None or not self.threshold.is_integer():
            raise ValueError("nonmonetary rules require whole numbers and no currency")
        return self


class SegmentInput(RequestModel):
    segment_id: str = Field(pattern=KEY_PATTERN)
    name: str = Field(min_length=2, max_length=120)
    equals: dict[str, str | int | float | bool] = Field(default_factory=dict, max_length=12)
    behavior: BehaviorRule | None = None
    value_rule: ValueRule | None = None

    @model_validator(mode="after")
    def require_rule(self) -> "SegmentInput":
        if not self.equals and self.behavior is None and self.value_rule is None:
            raise ValueError("at least one attribute, behavior or value rule is required")
        return self


class EventInput(RequestModel):
    event_id: str = Field(pattern=KEY_PATTERN)
    customer_id: str = Field(pattern=KEY_PATTERN)
    name: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    occurred_at: AwareDatetime | None = None
    properties: dict[str, str | int | float | bool] = Field(default_factory=dict, max_length=32)


class IdentityInput(RequestModel):
    namespace: str = Field(pattern=r"^[a-z][a-z0-9_-]{1,39}$")
    # Opaque application identifier, not an email, telephone number or credential.
    external_id: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}$")


class IdentityEventInput(IdentityInput):
    event_id: str = Field(pattern=KEY_PATTERN)
    name: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    occurred_at: AwareDatetime | None = None
    properties: dict[str, str | int | float | bool] = Field(default_factory=dict, max_length=32)


class CreativeInput(RequestModel):
    creative_id: str = Field(pattern=KEY_PATTERN)
    channel: Channel
    title: str = Field(min_length=2, max_length=150)
    body: str = Field(min_length=2, max_length=2000)


class OfferInput(RequestModel):
    offer_id: str = Field(pattern=KEY_PATTERN)
    name: str = Field(min_length=2, max_length=150)
    amount: float = Field(ge=0, le=1000000, allow_inf_nan=False)
    max_redemptions: int = Field(ge=1, le=10000000)


class JourneyStepInput(RequestModel):
    channel: Channel
    creative_id: str = Field(pattern=KEY_PATTERN)
    offer_id: str | None = Field(default=None, pattern=KEY_PATTERN)
    delay_seconds: int = Field(ge=0, le=2592000)


class JourneyInput(RequestModel):
    journey_id: str = Field(pattern=KEY_PATTERN)
    name: str = Field(min_length=2, max_length=150)
    trigger_event: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    segment_id: str | None = Field(default=None, pattern=KEY_PATTERN)
    steps: list[JourneyStepInput] = Field(min_length=1, max_length=8)


class VariantInput(RequestModel):
    key: str = Field(pattern=KEY_PATTERN)
    weight: int = Field(ge=1, le=99, strict=True)


class ExperimentInput(RequestModel):
    experiment_id: str = Field(pattern=KEY_PATTERN)
    name: str = Field(min_length=2, max_length=150)
    metric_event: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z][a-zA-Z0-9_]*$")
    control: str = Field(pattern=KEY_PATTERN)
    variants: list[VariantInput] = Field(min_length=2, max_length=6)
    window_days: int = Field(default=7, ge=1, le=90)

    @model_validator(mode="after")
    def validate_allocation(self) -> "ExperimentInput":
        keys = [v.key for v in self.variants]
        if len(set(keys)) != len(keys) or self.control not in keys:
            raise ValueError("variants must be unique and include control")
        if sum(v.weight for v in self.variants) != 100:
            raise ValueError("variant weights must sum to 100")
        return self


class ExposureInput(RequestModel):
    customer_id: str = Field(pattern=KEY_PATTERN)
    request_id: str = Field(pattern=KEY_PATTERN)
    surface: str = Field(min_length=2, max_length=100)


class DeliveryReceiptInput(RequestModel):
    provider_event_id: str = Field(pattern=KEY_PATTERN)
    status: Literal["delivered", "failed", "bounced"]
    occurred_at: AwareDatetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ProcessDueInput(RequestModel):
    limit: int = Field(default=50, ge=1, le=200)


class PersonalizationInput(RequestModel):
    customer_id: str = Field(pattern=KEY_PATTERN)
    request_id: str = Field(pattern=KEY_PATTERN)
    placement: str = Field(min_length=2, max_length=100)
    candidate_action_ids: list[str] = Field(min_length=1, max_length=12)
    consent_state: StrictBool = True
    frequency_remaining: int = Field(ge=0, le=100, strict=True)
    budget_remaining: float = Field(ge=0, le=1000000, allow_inf_nan=False)

    @field_validator("candidate_action_ids")
    @classmethod
    def check_actions(cls, value: list[str]) -> list[str]:
        from growthevo.tools.contracts import validated_action_ids
        return validated_action_ids(value)


class PersonalizationExposureInput(RequestModel):
    surface: str = Field(min_length=2, max_length=100)


class ShadowVersionInput(RequestModel):
    version_id: str = Field(pattern=KEY_PATTERN)
    target_action_id: Literal["free_shipping", "coupon_10", "push_reminder", "email_guide"]
    placement: str = Field(min_length=2, max_length=100)
    synthetic: StrictBool = False


class ShadowReviewInput(RequestModel):
    action: Literal["acknowledge", "reject", "withdraw"]
    reason: str = Field(min_length=5, max_length=1000)
    expected_revision: int = Field(ge=0, le=2, strict=True)


class ShadowComparisonInput(RequestModel):
    comparison_id: str = Field(pattern=KEY_PATTERN)
    champion_version: str = Field(pattern=KEY_PATTERN)
    challenger_version: str = Field(pattern=KEY_PATTERN)


class GrowthEvolutionAnalyzeInput(RequestModel):
    comparison_id: str = Field(pattern=KEY_PATTERN)


class GrowthEvolutionReviewInput(RequestModel):
    action: Literal["accept_for_investigation", "dismiss"]
    reason: str = Field(min_length=5, max_length=1000)
    expected_revision: int = Field(ge=0, le=1, strict=True)
