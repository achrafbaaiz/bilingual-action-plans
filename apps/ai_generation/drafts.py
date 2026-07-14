"""Draft action-plan proposal services."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from django.core.exceptions import ValidationError

from apps.ai_generation.prompts import PromptRequest, action_plan_draft_prompt
from apps.ai_generation.providers import AIProvider, ProviderResponse
from apps.departments.models import Department
from apps.departments.permissions import require_department_access

ProviderCallable = Callable[[PromptRequest], dict[str, Any]]
DraftProvider = AIProvider | ProviderCallable


@dataclass(frozen=True)
class DraftActionItemProposal:
    objective: str
    measure: str
    rationale: str


@dataclass(frozen=True)
class DraftActionPlanProposal:
    prompt_version: str
    language: str
    department: Department
    year: int
    items: tuple[DraftActionItemProposal, ...]
    uncertainties: tuple[str, ...]
    source_references: tuple[str, ...]


def generate_draft_action_plan(
    *,
    actor,
    department: Department,
    year: int,
    language: str,
    source_context: list[dict[str, Any]],
    provider: DraftProvider,
) -> DraftActionPlanProposal:
    require_department_access(actor, department)
    prompt = action_plan_draft_prompt(
        language=language,
        department=department.name_fr,
        year=year,
        source_context=source_context,
    )
    response = _provider_payload(provider, prompt)
    _validate_response(response)
    return DraftActionPlanProposal(
        prompt_version=prompt.version,
        language=language,
        department=department,
        year=year,
        items=tuple(
            DraftActionItemProposal(
                objective=item["objective"].strip(),
                measure=item["measure"].strip(),
                rationale=item["rationale"].strip(),
            )
            for item in response["items"]
        ),
        uncertainties=tuple(response["uncertainties"]),
        source_references=tuple(response["source_references"]),
    )


def _validate_response(response: dict[str, Any]) -> None:
    if not isinstance(response, dict):
        raise ValidationError("Provider response must be an object.")
    for key in ["items", "uncertainties", "source_references"]:
        if key not in response:
            raise ValidationError(f"Provider response is missing {key}.")
    if not isinstance(response["items"], list):
        raise ValidationError("Provider items must be a list.")
    for item in response["items"]:
        if not isinstance(item, dict):
            raise ValidationError("Provider item must be an object.")
        for key in ["objective", "measure", "rationale"]:
            if not str(item.get(key, "")).strip():
                raise ValidationError(f"Provider item is missing {key}.")
    if not isinstance(response["uncertainties"], list) or not isinstance(
        response["source_references"],
        list,
    ):
        raise ValidationError("Provider metadata must be lists.")


def _provider_payload(provider: DraftProvider, prompt: PromptRequest) -> dict[str, Any]:
    if hasattr(provider, "generate"):
        response = provider.generate(prompt)
        if not isinstance(response, ProviderResponse):
            raise ValidationError("Provider returned an invalid response.")
        return response.payload
    return provider(prompt)
