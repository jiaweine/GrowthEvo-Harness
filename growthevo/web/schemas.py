from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from growthevo.tools.contracts import KNOWN_ACTION_IDS, validated_action_ids as _validated_action_ids


ClaimType = Literal["FACT", "ESTIMATE", "INFERENCE", "HYPOTHESIS", "IDEA"]
EvidenceTier = Literal["A", "B", "C", "D"]
ActionId = Annotated[str, Field(min_length=1, max_length=128)]
GuardrailName = Annotated[str, Field(min_length=1, max_length=128)]


class RequestModel(BaseModel):
    # Safety/governance APIs must fail closed on misspelled contract fields and
    # normalize accidental surrounding whitespace before length validation.
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class AgentPlanRequest(RequestModel):
    goal: str = Field(min_length=3, max_length=4000)
    budget_limit: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    primary_metric: str = Field(default="incremental_profit", min_length=1, max_length=128)
    guardrails: list[GuardrailName] = Field(default_factory=list, max_length=64)


class AgentRunRequest(RequestModel):
    # Correlation only; never an identity, resume credential, or overwrite key.
    request_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")
    goal: str = Field(min_length=3, max_length=4000)
    allow_draft_writes: StrictBool = False
    max_steps: int | None = Field(default=None, ge=1, le=8)


class AgentResumeRequest(RequestModel):
    allow_draft_writes: StrictBool = False


class UiStepReceipt(RequestModel):
    step_index: int = Field(ge=0, le=7, strict=True)
    status: Literal["confirmed", "failed"]


class AgentUiConfirmation(RequestModel):
    token: str = Field(min_length=40, max_length=100)
    receipts: list[UiStepReceipt] = Field(min_length=1, max_length=8)


class ApprovalDecisionRequest(RequestModel):
    decision: Literal["approve_shadow", "approve_1", "approve_5", "approve_25", "reject", "return"]
    note: str = Field(min_length=1, max_length=1000)


class DecisionRequest(RequestModel):
    entity_id: str = Field(min_length=1, max_length=256)
    placement: str = Field(min_length=1, max_length=128)
    context: dict[str, Any] = Field(default_factory=dict, max_length=128)
    candidate_action_ids: list[ActionId] | None = Field(default=None, max_length=64)
    # Consent is a hard safety boundary. Do not coerce strings such as "yes" or
    # integers into truthy values; clients must send a real JSON boolean.
    consent_state: StrictBool = True
    frequency_remaining: int = Field(default=1, ge=0)
    budget_remaining: float = Field(default=1000.0, ge=0, allow_inf_nan=False)
    context_freshness_seconds: int = Field(default=0, ge=0)

    @field_validator("candidate_action_ids")
    @classmethod
    def validate_candidate_action_ids(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _validated_action_ids(value)


class CampaignDraftRequest(RequestModel):
    name: str = Field(min_length=2, max_length=200)
    goal: str = Field(min_length=3, max_length=1000)
    audience: str = Field(min_length=2, max_length=500)
    budget: float = Field(ge=0, allow_inf_nan=False)
    candidate_action_ids: list[ActionId] = Field(
        default_factory=lambda: ["NO_TREATMENT", "free_shipping"],
        max_length=64,
    )

    @field_validator("candidate_action_ids")
    @classmethod
    def validate_campaign_actions(cls, value: list[str]) -> list[str]:
        validated = _validated_action_ids(value)
        if "NO_TREATMENT" not in validated:
            validated.insert(0, "NO_TREATMENT")
        return validated
